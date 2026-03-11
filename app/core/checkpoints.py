import time
from copy import deepcopy
from typing import Any

from .config_store import load_config, save_config

_BATCH_KEY = "batch_checkpoint_v1"
_FLOW_KEY = "flow_checkpoint_v1"


def _safe_cfg() -> dict:
    cfg = load_config()
    return cfg if isinstance(cfg, dict) else {}


def _safe_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def load_batch_checkpoint() -> dict:
    cfg = _safe_cfg()
    data = _safe_dict(cfg.get(_BATCH_KEY))
    return deepcopy(data)


def save_batch_checkpoint(
    mode: str,
    rows: list[dict],
    cursor: int = 0,
    done_keys: list[str] | None = None,
):
    cfg = _safe_cfg()
    data = _safe_dict(cfg.get(_BATCH_KEY))
    data[mode] = {
        "rows": deepcopy(rows),
        "cursor": int(cursor),
        "done_keys": list(done_keys or []),
        "updated_at": time.time(),
    }
    cfg[_BATCH_KEY] = data
    save_config(cfg)


def clear_batch_checkpoint(mode: str):
    cfg = _safe_cfg()
    data = _safe_dict(cfg.get(_BATCH_KEY))
    if mode in data:
        data.pop(mode, None)
        cfg[_BATCH_KEY] = data
        save_config(cfg)


def load_flow_checkpoint(flow_name: str, resume_key: str) -> dict:
    cfg = _safe_cfg()
    all_flows = _safe_dict(cfg.get(_FLOW_KEY))
    flow_data = _safe_dict(all_flows.get(flow_name))
    cp = _safe_dict(flow_data.get(resume_key))
    return deepcopy(cp)


def save_flow_checkpoint(flow_name: str, resume_key: str, checkpoint: dict):
    cfg = _safe_cfg()
    all_flows = _safe_dict(cfg.get(_FLOW_KEY))
    flow_data = _safe_dict(all_flows.get(flow_name))
    payload = deepcopy(_safe_dict(checkpoint))
    payload["updated_at"] = time.time()
    flow_data[resume_key] = payload
    all_flows[flow_name] = flow_data
    cfg[_FLOW_KEY] = all_flows
    save_config(cfg)


def clear_flow_checkpoint(flow_name: str, resume_key: str):
    cfg = _safe_cfg()
    all_flows = _safe_dict(cfg.get(_FLOW_KEY))
    flow_data = _safe_dict(all_flows.get(flow_name))
    if resume_key in flow_data:
        flow_data.pop(resume_key, None)
        all_flows[flow_name] = flow_data
        cfg[_FLOW_KEY] = all_flows
        save_config(cfg)
