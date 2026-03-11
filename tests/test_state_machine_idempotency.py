import unittest
from unittest.mock import patch

from app.automation.state_machine import FlowStateMachine, FlowStep
from app.core.idempotency import IdempotencyGuard


class IdempotencyGuardTests(unittest.TestCase):
    def test_acquire_complete_and_duplicate(self):
        guard = IdempotencyGuard(ttl_seconds=120)
        key = guard.make_key("demo", {"a": 1})

        self.assertTrue(guard.acquire(key))
        self.assertFalse(guard.acquire(key))  # inflight duplicate

        guard.complete(key, success=True)
        self.assertFalse(guard.acquire(key))  # completed duplicate

        guard.complete(key, success=False)
        self.assertTrue(guard.acquire(key))


class FlowStateMachineTests(unittest.TestCase):
    def test_resume_skips_completed_step(self):
        store = {}
        calls = []

        def fake_load(flow_name, resume_key):
            return store.get((flow_name, resume_key), {})

        def fake_save(flow_name, resume_key, payload):
            store[(flow_name, resume_key)] = payload

        def fake_clear(flow_name, resume_key):
            store.pop((flow_name, resume_key), None)

        failing = {"flag": True}

        def step1():
            calls.append("step1")
            return True

        def step2():
            calls.append("step2")
            if failing["flag"]:
                failing["flag"] = False
                return False
            return True

        with (
            patch("app.automation.state_machine.load_flow_checkpoint", fake_load),
            patch("app.automation.state_machine.save_flow_checkpoint", fake_save),
            patch("app.automation.state_machine.clear_flow_checkpoint", fake_clear),
        ):
            machine = FlowStateMachine(
                flow_name="demo_flow",
                resume_key="abc",
                steps=[FlowStep("step1", step1), FlowStep("step2", step2)],
            )
            self.assertFalse(machine.run())
            # Run again; step1 should be skipped because checkpoint says completed.
            self.assertTrue(machine.run())

        self.assertEqual(calls, ["step1", "step2", "step2"])

    def test_step_event_callback_is_called(self):
        events = []

        machine = FlowStateMachine(
            flow_name="event_flow",
            resume_key="event-key",
            steps=[
                FlowStep("step1", lambda: True),
                FlowStep("step2", lambda: True),
            ],
            on_step_event=lambda evt, idx, total, name: events.append((evt, idx, total, name)),
        )
        self.assertTrue(machine.run())
        self.assertIn(("started", 1, 2, "step1"), events)
        self.assertIn(("completed", 2, 2, "step2"), events)
        self.assertIn(("flow_done", 2, 2, ""), events)


if __name__ == "__main__":
    unittest.main()
