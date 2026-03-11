import os
import tempfile
import unittest
from unittest.mock import patch

from app.automation.retry_policy import RetryPolicy
from app.automation.state_machine import FlowStateMachine, FlowStep
from app.core import config_store
from app.core.checkpoints import (
    clear_batch_checkpoint,
    load_batch_checkpoint,
    load_flow_checkpoint,
    save_batch_checkpoint,
)
from app.core.idempotency import IdempotencyGuard
from app.core.runtime_monitor import BatchMemoryTracker
from app.domain.parsers import parse_pasted_block


class SmokeE2ETests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_cfg = config_store.CONFIG_FILE
        self.old_legacy = config_store.LEGACY_CONFIG_FILE
        config_store.CONFIG_FILE = os.path.join(self.tmp.name, "config.json")
        config_store.LEGACY_CONFIG_FILE = os.path.join(self.tmp.name, "legacy_config.json")

    def tearDown(self):
        config_store.CONFIG_FILE = self.old_cfg
        config_store.LEGACY_CONFIG_FILE = self.old_legacy
        self.tmp.cleanup()

    def test_smoke_core_pipeline_resume(self):
        rows = parse_pasted_block("Nguyen Van A\tCMND\t012345678901-01/01\t1\t20k")
        self.assertEqual(len(rows), 1)
        save_batch_checkpoint(mode="direct", rows=rows, done_keys=[])
        loaded_batch = load_batch_checkpoint()
        self.assertIn("direct", loaded_batch)
        self.assertEqual(len(loaded_batch["direct"]["rows"]), 1)

        guard = IdempotencyGuard(ttl_seconds=120)
        idem_key = guard.make_key("smoke", rows[0])
        self.assertTrue(guard.acquire(idem_key))
        guard.complete(idem_key, success=True)
        self.assertFalse(guard.acquire(idem_key))

        retry_policy = RetryPolicy(max_attempts=3, base_delay_ms=100, max_delay_ms=600)
        self.assertGreaterEqual(retry_policy.delay_ms(0), 100)

        tracker = BatchMemoryTracker(warn_threshold_mb=99999, sample_every_items=1)
        with patch("app.core.runtime_monitor.current_memory_mb", return_value=123.4):
            tracker.sample("smoke", processed_items=1, remaining_items=0)

        state = {"fail_once": True}

        def step_1():
            return True

        def step_2():
            if state["fail_once"]:
                state["fail_once"] = False
                return False
            return True

        machine = FlowStateMachine(
            flow_name="smoke_flow",
            resume_key=idem_key,
            steps=[FlowStep("prepare", step_1), FlowStep("execute", step_2)],
        )
        self.assertFalse(machine.run())
        self.assertTrue(machine.run())
        self.assertEqual(load_flow_checkpoint("smoke_flow", idem_key), {})

        clear_batch_checkpoint("direct")
        self.assertEqual(load_batch_checkpoint(), {})


if __name__ == "__main__":
    unittest.main()
