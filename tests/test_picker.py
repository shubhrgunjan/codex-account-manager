"""Regression tests for the local Codex app-server bridge."""

import json
import os
import runpy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

SCRIPT = Path(__file__).resolve().parents[1] / "cdx"


class PickerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), CDX_CWD_ONLY="")
        env.start()
        self.addCleanup(env.stop)
        self.module = runpy.run_path(str(SCRIPT))
        self.params = self.module["picker_params"]
        self.main = self.home / ".codex"
        self.main.mkdir()

    def test_all_directories_and_accounts_preserve_cursors(self):
        for cursor in [None, "page-2"]:
            raw = dict(
                currentAccountOnly=True,
                cwd="/launch",
                cursor=cursor,
                limit=25,
                searchTerm="find",
                archived=True,
                sourceKinds=["cli"],
                modelProviders=["one"],
            )
            result = self.params(raw, Path("/launch"), [])
            self.assertIsNone(result["cwd"])
            self.assertFalse(result["currentAccountOnly"])
            self.assertEqual(result["modelProviders"], [])
            self.assertIn("vscode", result["sourceKinds"])
            for key in ["cursor", "limit", "searchTerm", "archived"]:
                self.assertEqual(raw[key], result[key])
        os.environ["CDX_CWD_ONLY"] = "1"
        self.assertEqual(self.params({}, Path("/launch"), [])["cwd"], "/launch")
        self.assertIsNone(self.params({}, Path("/launch"), ["--all"])["cwd"])

    def test_do_not_modify_unrelated_thread_queries(self):
        for raw in [
            dict(ancestorThreadId="a"),
            dict(includedThreadIds=[]),
            dict(sectionId="a"),
            dict(sourceKinds=["subAgentThreadSpawn"]),
        ]:
            self.assertIsNone(self.params(raw, self.home, []))

    def test_picker_labels_and_deduplicates(self):
        rows = dict(
            data=[dict(id="1", cwd=str(self.home / "repo"), preview="Build")], nextCursor="next"
        )
        self.module["label_rows"](rows, [dict(id="1"), dict(id="2", cwd="/other", name="Test")])
        self.assertEqual([r["name"] for r in rows["data"]], ["[~/repo] Build", "[/other] Test"])
        self.assertEqual(rows["nextCursor"], "next")

    def test_shared_databases_and_per_profile_login(self):
        for profile in ("2", "work"):
            target = self.module["ACCOUNTS"] / profile
            target.mkdir(parents=True)
            db = self.module["shared_db"](target)
            self.assertEqual((db / "state_5.sqlite").resolve(), self.main / "state_5.sqlite")
            self.assertEqual(
                (target / "thread-writer-locks").resolve(), self.main / "thread-writer-locks"
            )
            self.assertFalse((db / "auth.json").exists())
            self.assertFalse((db / "logs_2.sqlite").exists())
            self.assertFalse((db / "memories_1.sqlite").exists())

    def test_sessions_from_older_profile_indexes(self):
        sid = str(uuid4())
        private = self.module["ACCOUNTS"] / "2"
        folder = private / "sessions/2026/01/01"
        folder.mkdir(parents=True)
        path = folder / f"rollout-2026-01-01T01-01-00-{sid}.jsonl"
        path.write_text(
            json.dumps(dict(type="session_meta", payload=dict(id=sid, cwd="/other", source="cli")))
            + "\n"
        )
        names = {"main": "main", "work": "2"}
        query = self.params({}, self.home, [])
        legacy = self.module["legacy_rows"]
        self.assertEqual([row["id"] for row in legacy(names, query)], [sid])
        self.assertFalse(legacy(names, dict(query, cursor="next")))
        self.assertFalse(legacy(names, dict(query, archived=True)))
        self.assertFalse(legacy(names, dict(query, cwd="/here")))
        self.assertFalse((self.main / "sessions").exists())
        self.module["restore_legacy"](sid, names, self.main)
        self.assertEqual((self.main / path.relative_to(private)).read_bytes(), path.read_bytes())
        with sqlite3.connect(self.main / "state_5.sqlite") as db:
            db.execute("create table threads(id text)")
            db.execute("insert into threads values (?)", (sid,))
        self.assertFalse(legacy(names, query))
