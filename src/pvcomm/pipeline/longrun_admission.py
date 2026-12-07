"""Shared production identity and offline row admission; never changes source labels."""

from pathlib import Path
from typing import Any

from pvcomm.config.longrun import LongRunConfig


def production_plan(root: Path) -> LongRunConfig | None:
    path = root / "truth/longrun/effective.json"
    if not path.exists():
        return None  # Historical development fixtures/runs have no long-run contract.
    plan = LongRunConfig.model_validate_json(path.read_bytes())
    return plan if plan.purpose == "longrun_production" else None


def row_eligibility(index: dict[str, Any], label: dict[str, Any]) -> dict[str, bool]:
    known = (
        label["service_label_status"] == "valid"
        and label["service_at_end"] in (0, 1)
        and label["service_any"] in (0, 1)
        and not label["business_mask_ids"]
    )
    local = known and not index["m0_m1_input_mask_ids"]
    peer = local and not index["m2_input_mask_ids"]
    return {"M0": local, "M1": local, "M2": peer, "M2-without-rule-proxies": peer}
