import time
from dataclasses import dataclass
from typing import Callable

from ..core.checkpoints import (
    clear_flow_checkpoint,
    load_flow_checkpoint,
    save_flow_checkpoint,
)
from ..core.logging import get_logger

_logger = get_logger(__name__)


@dataclass(frozen=True)
class FlowStep:
    name: str
    action: Callable[[], bool]


StepEventCallback = Callable[[str, int, int, str], None]


class FlowStateMachine:
    """
    Small state-machine runner with checkpoint persistence.
    """

    def __init__(
        self,
        flow_name: str,
        resume_key: str,
        steps: list[FlowStep],
        on_step_event: StepEventCallback | None = None,
    ):
        self.flow_name = flow_name
        self.resume_key = resume_key
        self.steps = steps
        self.on_step_event = on_step_event

    def _load_state(self) -> dict:
        cp = load_flow_checkpoint(self.flow_name, self.resume_key)
        completed = cp.get("completed_steps", [])
        if not isinstance(completed, list):
            completed = []
        return {
            "completed_steps": set(str(x) for x in completed),
            "failed_step": cp.get("failed_step", ""),
            "started_at": cp.get("started_at", time.time()),
        }

    def _save_state(self, completed_steps: set[str], failed_step: str = ""):
        save_flow_checkpoint(
            self.flow_name,
            self.resume_key,
            {
                "completed_steps": sorted(completed_steps),
                "failed_step": failed_step or "",
                "started_at": time.time(),
            },
        )

    def run(self) -> bool:
        state = self._load_state()
        completed = state["completed_steps"]
        total_steps = len(self.steps)

        for step_idx, step in enumerate(self.steps, start=1):
            if step.name in completed:
                _logger.info(
                    "SM[%s] skip completed step=%s key=%s",
                    self.flow_name,
                    step.name,
                    self.resume_key,
                )
                if self.on_step_event:
                    self.on_step_event("skipped", step_idx, total_steps, step.name)
                continue

            _logger.info("SM[%s] run step=%s key=%s", self.flow_name, step.name, self.resume_key)
            if self.on_step_event:
                self.on_step_event("started", step_idx, total_steps, step.name)
            ok = bool(step.action())
            if not ok:
                self._save_state(completed_steps=completed, failed_step=step.name)
                _logger.warning(
                    "SM[%s] failed step=%s key=%s",
                    self.flow_name,
                    step.name,
                    self.resume_key,
                )
                if self.on_step_event:
                    self.on_step_event("failed", step_idx, total_steps, step.name)
                return False

            completed.add(step.name)
            self._save_state(completed_steps=completed, failed_step="")
            if self.on_step_event:
                self.on_step_event("completed", step_idx, total_steps, step.name)

        clear_flow_checkpoint(self.flow_name, self.resume_key)
        _logger.info("SM[%s] done key=%s", self.flow_name, self.resume_key)
        if self.on_step_event:
            self.on_step_event("flow_done", total_steps, total_steps, "")
        return True
