"""End-to-end tests. A temporary HOME and fake Codex replace all real accounts."""

import fcntl
import json
import os
import pty
import shutil
import subprocess
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CDX = HERE.parent / "cdx"


class ManagerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.env = dict(
            os.environ,
            HOME=str(self.base),
            PATH=f"{self.base}:{os.environ['PATH']}",
            COLUMNS="90",
            CODEX_HOME="ignored",
            OPENAI_API_KEY="placeholder",
            CODEX_API_KEY="placeholder",
            CODEX_ACCESS_TOKEN="placeholder",
        )
        self.env.pop("CDX_LOCAL_ONLY", None)
        self.env.pop("CDX_CWD_ONLY", None)
        fake = self.base / "codex"
        shutil.copyfile(HERE / "fake_codex.py", fake)
        fake.chmod(0o700)
        self.main = self.base / ".codex"
        self.main.mkdir()
        (self.main / "signed-in").write_text("sam")
        self.root = self.base / ".local/share/cdx"
        self.accounts = self.root / "accounts"

    def cli(self, *args, ok=True, reply=""):
        p = subprocess.run(
            [CDX, *args],
            env=self.env,
            cwd=self.base,
            input=reply,
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertEqual(p.returncode == 0, ok, (args, p))
        return p.stdout + p.stderr

    def rollout(self, home, sid, directory=None, source="cli", title="Printer dashboard"):
        folder = home / "sessions/2026/01/02"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"rollout-2026-01-02T03-04-05-{sid}.jsonl"
        meta = dict(id=sid, cwd=str(directory or self.base), source=source)
        path.write_text(json.dumps(dict(type="session_meta", payload=meta)) + "\n")
        with (home / "session_index.jsonl").open("a") as index:
            index.write(json.dumps(dict(id=sid, thread_name=title)) + "\n")
        return path

    def test_shared_resume_and_return(self):
        self.cli("login", "2")
        self.cli("login", "3")
        two, three = self.accounts / "2", self.accounts / "3"
        sid = str(uuid.uuid4())
        original = self.rollout(two, sid)
        (two / "auth.json").write_text("private")
        (two / "config.toml").write_text("private")
        other = self.rollout(two, str(uuid.uuid4()))
        self.cli("rename", "2", "work")
        self.assertIn("[work]", self.cli("3", "resume", "--list"))
        self.assertFalse((three / "sessions").exists())
        args = ["resume", sid, "keep prompt intact"]
        self.assertEqual(json.loads(self.cli("3", *args)), [str(three), args])
        copy = three / original.relative_to(two)
        self.assertEqual(copy.read_bytes(), original.read_bytes())
        self.assertEqual(copy.stat().st_mode & 0o777, 0o600)
        self.assertFalse((three / other.relative_to(two)).exists())
        self.assertFalse((three / "auth.json").exists())
        self.assertNotIn("private", (three / "config.toml").read_text())
        with copy.open("a") as f:
            f.write('{"turn": 1}\n')
        self.assertNotEqual(original.read_bytes(), copy.read_bytes())
        self.assertEqual(self.cli("resume", "--list").count(sid), 1)
        self.cli("work", "resume", sid)
        self.assertEqual(original.read_bytes(), copy.read_bytes())
        self.assertEqual((two / "signed-in").read_text(), "2")

    def test_directory_filter_and_last(self):
        self.cli("login", "2")
        sid, elsewhere, batch = (str(uuid.uuid4()) for _ in range(3))
        source = self.rollout(self.main, sid, source="vscode")
        self.rollout(self.main, elsewhere, self.root, title="Different folder")
        self.rollout(self.main, batch, source="exec")
        listing = self.cli("2", "resume", "--list")
        self.assertIn(sid, listing)
        self.assertIn(elsewhere, listing)
        self.env["CDX_CWD_ONLY"]="1"
        self.assertNotIn(elsewhere,self.cli("2","resume","--list"))
        self.env.pop("CDX_CWD_ONLY")
        self.assertNotIn(batch, listing)
        self.assertIn(batch, self.cli("2", "resume", "--list", "--include-non-interactive"))
        self.assertIn(elsewhere, self.cli("2", "resume", "--list", "--all"))
        self.assertIn(elsewhere, self.cli("2", "-C", str(self.root), "resume", "--list"))
        self.assertEqual(json.loads(self.cli("2", "resume", "--last"))[1], ["resume", sid])
        self.assertTrue((self.accounts / "2" / source.relative_to(self.main)).exists())
        self.assertEqual(json.loads(self.cli("2", "fork", "Printer dashboard"))[1], ["fork", sid])

    def test_picker_and_directory_after_id(self):
        self.cli("login", "2")
        sid = str(uuid.uuid4())
        self.rollout(self.main, sid)
        master, slave = pty.openpty()
        try:
            os.write(master, b"1\n")
            result = subprocess.run(
                [CDX, "2", "resume"], env=self.env, cwd=self.base, stdin=slave,
                capture_output=True, text=True, timeout=10, check=True,
            )
        finally:
            os.close(slave)
            os.close(master)
        self.assertIn("Printer dashboard", result.stdout)
        self.assertIn(json.dumps(["resume", sid]), result.stdout)
        other = str(uuid.uuid4())
        path = self.rollout(self.main, other, self.root)
        self.cli("2", "resume", other, "-C", str(self.root))
        self.assertTrue((self.accounts / "2" / path.relative_to(self.main)).exists())

    def test_conflicts_and_busy_threads(self):
        self.cli("login", "2")
        sid = str(uuid.uuid4())
        first = self.rollout(self.main, sid)
        locks = self.main / "thread-writer-locks"
        locks.mkdir()
        with (locks / f"{sid}.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn("open in main", self.cli("2", "resume", sid, ok=False))
        self.assertFalse((self.accounts / "2/sessions").exists())
        second = self.rollout(self.accounts / "2", sid)
        for i, path in enumerate((first, second)):
            with path.open("a") as f:
                f.write(json.dumps({"branch": i}) + "\n")
        before = [p.read_bytes() for p in (first, second)]
        self.assertIn("Conflicting histories", self.cli("2", "resume", sid, ok=False))
        self.assertEqual([p.read_bytes() for p in (first, second)], before)
        self.env["CDX_LOCAL_ONLY"] = "1"
        self.assertEqual(json.loads(self.cli("2", "resume", sid))[1], ["resume", sid])

    def test_malformed_files_symlinks_and_passthrough(self):
        self.cli("login", "2")
        sid = str(uuid.uuid4())
        path = self.rollout(self.main, sid)
        bad = self.rollout(self.main, str(uuid.uuid4()))
        bad.write_text("{")
        with (self.main / "session_index.jsonl").open("a") as index:
            index.write("invalid")
        self.assertIn(sid, self.cli("2", "resume", "--list"))
        for args in (["resume", "--help"], ["resume", "--cloud", sid], ["exec", "resume this"]):
            self.assertEqual(json.loads(self.cli("2", *args))[1], args)
        target = self.accounts / "2/sessions"
        self.assertFalse(target.exists())
        target.symlink_to(self.base, target_is_directory=True)
        self.assertIn("symlink", self.cli("2", "resume", sid, ok=False))
        self.assertFalse((self.base / path.relative_to(self.main / "sessions")).exists())

    def test_privacy_and_identity(self):
        self.cli("add", "work")
        self.cli("add", "missing")
        for cmd in ("list", "status"):
            text = self.cli(cmd)
            self.assertIn("sam@example.com", text)
            self.assertIn("work@example.com", text)
            self.assertIn("email unavailable", text)
            if cmd == "list":
                self.assertFalse((self.main / "queried").exists())
            self.assertNotIn("@", self.cli(cmd, "--no-email"))
            self.assertNotIn("@", self.cli(cmd, "--json"))
            rows = json.loads(self.cli(cmd, "--json", "--email"))
            self.assertEqual(rows[0]["email"], "sam@example.com")
        self.cli("status", "--email", "--no-email", ok=False)

    def test_available_resets_per_account(self):
        self.cli("add", "zero")
        self.cli("add", "work")  # No reset count reported.
        self.cli("add", "expired")
        label = "Total resets available"
        text = self.cli("status", "--no-email")
        self.assertEqual(text.count(label), 8)
        self.assertIn(f"{label}  2", text)
        self.assertIn(f"{label}  0", self.cli("status", "zero"))
        self.assertIn(f"{label}  unavailable", self.cli("status", "work"))
        self.assertNotIn(label, self.cli("list", "--no-email"))
        rows = json.loads(self.cli("status", "--json"))
        counts = {row["name"]: row["reset_credits"] for row in rows}
        self.assertEqual(counts["main"], 2)
        self.assertEqual(counts["zero"], 0)
        for name in ("work", "expired", "2"):
            self.assertIsNone(counts[name])

    def test_limits_and_errors(self):
        self.cli("add", "work")
        self.cli("add", "expired", "--device-auth")
        text = self.cli("status")
        for phrase in ("75% left", "50% left", "extra", "0% left", "cdx login expired"):
            self.assertIn(phrase, text)
        self.assertNotIn("sensitive", text)
        data = self.cli("status", "--json")
        self.assertNotIn("opaque-id", data)
        rows = json.loads(data)
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0]["limits"][0]["windows"][0]["left_percent"], 75)
        self.assertEqual(rows[1]["login"], "signed out")
        self.assertIsNone(rows[-1]["limits"][0]["windows"][0]["resets_at"])
        self.assertNotIn("work@example.com", self.cli("status", "main"))
        self.cli("status", "2", ok=False)
        self.cli("status", "--invalid", ok=False)

    def test_isolation(self):
        self.cli("add", "work")
        self.cli("add", "other")
        self.cli("use", "work")

        def process(name):
            args = ["exec", "keep this argument whole", "--json"]
            self.assertEqual(json.loads(self.cli(name, *args)), [str(self.accounts / name), args])
            self.assertEqual((self.accounts / name).stat().st_mode & 0o777, 0o700)

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(process, ["work", "other"]))
        self.cli("logout", "other")
        self.cli("use", "other", ok=False)
        self.assertEqual(json.loads(self.cli())[0], str(self.accounts / "work"))
        self.cli("login", "other")
        self.assertEqual(json.loads(self.cli("main"))[0], str(self.main))

    def test_rename_remove_reuse(self):
        self.assertIn("Sign in to ChatGPT", self.cli("2"))
        self.cli("use", "2")
        self.cli("rename", "2", "team")
        self.assertEqual(json.loads(self.cli())[0], str(self.accounts / "2"))
        self.cli("rename", "team", "3", ok=False)
        self.cli("add")
        self.assertNotEqual(json.loads(self.cli("2"))[0], str(self.accounts / "2"))
        self.cli("rename", "main", "personal")
        self.cli("remove", "personal", reply="y\n", ok=False)
        self.cli("remove", "team", reply="n\n")
        self.assertIn("* team", self.cli("list"))
        history = self.accounts / "2" / "history"
        history.write_text("previous session")
        self.cli("remove", "team", reply="y\n")
        self.assertEqual(history.read_text(), "previous session")
        self.assertFalse((self.accounts / "2" / "signed-in").exists())
        self.assertEqual(json.loads(self.cli())[0], str(self.main))
        self.cli("rename", "personal", "main")
        self.cli("rm", "4", reply="yes\n")
        self.cli("4", ok=False)

    def test_validation_and_concurrency(self):
        for name in ("main", "../outside", "bad name", "--help", "list", "a/b", ""):
            self.cli("add", name, ok=False)
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda _: self.cli("add"), range(3)))
        self.cli("rename", "8", "10")
        listed = self.cli("ls", "--no-email")
        self.assertLess(listed.index("  7 "), listed.index("  10 "))
        self.assertIn("  6 ", listed)


if __name__ == "__main__":
    unittest.main()
