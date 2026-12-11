import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from AgentRelay.agentrelay.core import (
    RelayError, Result, Store, execute, handoff, quota_error, relay,
)
from AgentRelay.agentrelay.providers import command, install
from AgentRelay.agentrelay.cli import retry_quotas


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = Store(self.root / "state")
        self.session = self.store.create("Construir app SDD", self.root)
        memory = self.store.load(self.session)["checkpoint"]
        memory["decisions"] = ["Usar SQLite, nao Postgres"]
        memory["next_step"] = "Criar migrations"
        self.store.checkpoint(self.session, memory)
        self.memory = memory
        self.patcher = patch("agentrelay.core.executable", return_value="/fake/cli")
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.command_patcher = patch("agentrelay.providers.executable", return_value="/fake/cli")
        self.command_patcher.start()
        self.addCleanup(self.command_patcher.stop)

    def reply(self, checkpoint=None):
        return Result(0, json.dumps({
            "answer": "Pronto", "checkpoint": checkpoint or self.memory,
        }), "")

    def test_quota_moves_exact_memory_and_recovery_warning(self):
        prompts = []

        def runner(argv, cwd, timeout, reply):
            prompts.append(argv[-1])
            return Result(1, "", "usage_limit_reached") if len(prompts) == 1 else self.reply()

        answer, provider = relay(self.store, self.session, "Continue",
                                 ["codex", "cursor"], {}, runner=runner)
        self.assertEqual((answer, provider), ("Pronto", "cursor"))
        for prompt in prompts:
            self.assertIn("Usar SQLite, nao Postgres", prompt)
            self.assertIn("Criar migrations", prompt)
        self.assertIn("pode ter modificado arquivos", prompts[1])
        self.assertNotIn("pode ter modificado arquivos", prompts[0])
        self.assertEqual(self.store.load(self.session)["turns"], 1)

    def test_model_disabled_does_not_fallback(self):
        calls = []

        def runner(*args):
            calls.append(1)
            return Result(1, "", "Model 'qmodel_latest' is disabled")

        with self.assertRaisesRegex(RelayError, "nao e cota"):
            relay(self.store, self.session, "Continue", ["qwen", "cursor"], {}, runner=runner)
        self.assertEqual(len(calls), 1)
        state = self.store.load(self.session)
        self.assertEqual(state["checkpoint"], self.memory)
        self.assertEqual(state["pending_request"], "Continue")

    def test_all_quotas_preserve_checkpoint_on_disk(self):
        with self.assertRaisesRegex(RelayError, "Nenhuma CLI"):
            relay(self.store, self.session, "Continue", ["codex", "cursor"], {},
                  runner=lambda *args: Result(1, "", "quota exceeded"))
        reloaded = Store(self.store.root)
        self.assertEqual(reloaded.load(self.session)["checkpoint"], self.memory)

    def test_invalid_response_preserves_checkpoint(self):
        with self.assertRaisesRegex(RelayError, "contrato JSON"):
            relay(self.store, self.session, "Continue", ["codex"], {},
                  runner=lambda *args: Result(0, "success-shaped invalid reply", ""))
        self.assertEqual(self.store.load(self.session)["checkpoint"], self.memory)

    def test_oversized_checkpoint_is_rejected_without_truncation(self):
        bad = dict(self.memory, progress=["x" * 9000])
        with self.assertRaisesRegex(RelayError, "8000"):
            relay(self.store, self.session, "Continue", ["codex"], {},
                  runner=lambda *args: self.reply(bad))
        self.assertEqual(self.store.load(self.session)["checkpoint"], self.memory)

    def test_new_turn_uses_last_confirmed_checkpoint_not_transcript(self):
        updated = dict(self.memory, progress=["Migrations testadas"], next_step="Criar API")
        relay(self.store, self.session, "Primeiro", ["codex"], {},
              runner=lambda *args: self.reply(updated))
        next_prompt = handoff(self.store.load(self.session), "Segundo")
        self.assertIn("Migrations testadas", next_prompt)
        self.assertIn("Criar API", next_prompt)
        self.assertNotIn("Primeiro", next_prompt)
        self.assertNotIn("pending_request", self.store.load(self.session))

    def test_structured_quota_at_exit_zero_and_normal_quote(self):
        self.assertTrue(quota_error(Result(0, '{"type":"error","message":"insufficient_quota"}', "")))
        self.assertFalse(quota_error(Result(0, '{"answer":"quota exceeded means no credits"}', "")))
        self.assertFalse(quota_error(Result(1, "", "429 rate limit: retry later")))
        self.assertFalse(quota_error(Result(1, "", "Authentication failed")))

    def test_exhausted_provider_stays_skipped_until_local_reactivation(self):
        calls = []

        def runner(argv, *args):
            calls.append(argv)
            return Result(1, "", "credits exhausted") if len(calls) == 1 else self.reply()

        relay(self.store, self.session, "Primeiro", ["codex", "cursor"], {}, runner=runner)
        calls.clear()
        relay(self.store, self.session, "Segundo", ["codex", "cursor"], {},
              runner=lambda argv, *args: (calls.append(argv) or self.reply()))
        self.assertEqual(len(calls), 1)
        self.assertNotIn("exec", calls[0])
        retry_quotas(self.store, self.session)
        self.assertNotIn("exhausted", self.store.load(self.session))

    def test_lock_prevents_concurrent_turn(self):
        with self.store.lock(self.session):
            with self.assertRaisesRegex(RelayError, "em uso"):
                relay(self.store, self.session, "Continue", ["codex"], {},
                      runner=lambda *args: self.reply())

    def test_invalid_session_path_and_order_rejected(self):
        with self.assertRaises(RelayError):
            self.store.load("../../secrets")
        with self.assertRaises(RelayError):
            relay(self.store, self.session, "Continue", ["codex", "codex"], {})

    def test_missing_cli_skips_without_billing(self):
        with patch("agentrelay.core.executable", side_effect=[None, "/fake/cli"]):
            answer, provider = relay(self.store, self.session, "Continue",
                                     ["qwen", "codex"], {}, runner=lambda *args: self.reply())
        self.assertEqual(provider, "codex")
        self.assertEqual(answer, "Pronto")

    def test_adapters_keep_default_permissions_and_user_model(self):
        for provider in ("codex", "agy", "cursor", "qwen", "copilot"):
            args = command(provider, "prompt", "user-model-id", False, self.root / "reply")
            self.assertIn("user-model-id", args)
            self.assertEqual(args[-1], "prompt")
            for unsafe in ("--force", "--yolo", "--allow-all", "--dangerously-skip-permissions"):
                self.assertNotIn(unsafe, args)

    def test_existing_install_is_idempotent(self):
        with patch("agentrelay.providers.checked") as checked:
            install("codex")
        checked.assert_not_called()

    def test_real_subprocess_and_reply_file(self):
        reply_path = self.root / "reply.txt"
        script = "from pathlib import Path; import sys; Path(sys.argv[1]).write_text(sys.argv[2])"
        result = execute([sys.executable, "-c", script, str(reply_path),
                          self.reply().stdout], self.root, 5, reply_path)
        self.assertEqual(result.code, 0)
        self.assertEqual(json.loads(result.reply)["answer"], "Pronto")

    def test_timeout_stops_and_does_not_fallback(self):
        reply_path = self.root / "reply.txt"
        result = execute([sys.executable, "-c", "import time; time.sleep(10)"],
                         self.root, 1, reply_path)
        self.assertEqual(result.code, -124)
        self.assertIn("Timeout", result.stderr)
        with self.assertRaisesRegex(RelayError, "nao e cota"):
            relay(self.store, self.session, "Continue", ["codex", "cursor"], {},
                  runner=lambda *args: result)


if __name__ == "__main__":
    unittest.main()
