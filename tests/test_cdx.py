"""End-to-end tests. A temporary HOME and fake Codex replace all real accounts."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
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
