from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from AgentRelay.agentrelay import live as live_mod
from AgentRelay.agentrelay.core import RelayError, Store
from AgentRelay.agentrelay.live import QuotaWatcher, live_handoff, next_provider


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root / "state")
        self.session = self.store.create("Objetivo X", self.root)
        for target in ("agentrelay.live.executable", "agentrelay.providers.executable"):
            patcher = patch(target, return_value="/fake/cli")
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_watcher_detects_quota_through_ansi_and_split_chunks(self):
        watcher = QuotaWatcher()
        self.assertFalse(watcher.feed(b"\x1b[31mYou've hit "))
        self.assertTrue(watcher.feed(b"your usage limit\x1b[0m"))
        self.assertFalse(QuotaWatcher().feed(b"tudo certo"))

    def test_handoff_has_memory_and_neutralizes_quota_phrases(self):
        state = self.store.load(self.session)
        text = live_handoff(state, "codex", "erro: you've hit your usage limit")
        self.assertIn("Objetivo X", text)
        self.assertIn("codex", text)
        self.assertFalse(QuotaWatcher().feed(text.encode()))

    def test_next_provider_skips_exhausted(self):
        state = self.store.load(self.session)
        state["exhausted"] = {"codex": "x"}
        self.assertEqual(next_provider(state, ["codex", "agy"]), "agy")
        self.assertIsNone(next_provider(state, ["codex"]))

    def test_quota_opens_terminal_with_next_provider_and_saves_tail(self):
        opened = []
        runner = lambda argv, cwd, watcher: (True, b"\x1b[1mquota exceeded\x1b[0m")
        with patch.object(live_mod.sys.stdin, "isatty", return_value=True), \
             patch.object(live_mod.sys.stdout, "isatty", return_value=True), \
             patch.object(live_mod, "confirm_switch", return_value=True):
            live_mod.live(self.store, self.session, ["codex", "agy"], {},
                          terminal=lambda argv, cwd: opened.append(argv), runner=runner)
        state = self.store.load(self.session)
        self.assertIn("codex", state["exhausted"])
        self.assertIn("quota exceeded", state["live_tail"])
        self.assertEqual(len(opened), 1)
        self.assertIn(self.session, opened[0])

    def test_no_next_provider_preserves_memory(self):
        runner = lambda argv, cwd, watcher: (True, b"quota exceeded")
        with patch.object(live_mod.sys.stdin, "isatty", return_value=True), \
             patch.object(live_mod.sys.stdout, "isatty", return_value=True):
            with self.assertRaises(RelayError):
                live_mod.live(self.store, self.session, ["codex"], {}, runner=runner)
        self.assertEqual(self.store.load(self.session)["checkpoint"]["objective"], "Objetivo X")

    def test_find_session_by_workspace_and_alias_block(self):
        from AgentRelay.agentrelay.cli import alias_block, find_session
        self.assertEqual(find_session(self.store, self.root), self.session)
        self.assertIsNone(find_session(self.store, self.root / "outra"))
        self.assertIn("alias copilot='agentrelay go --first copilot'", alias_block(["copilot"]))


if __name__ == "__main__":
    unittest.main()
