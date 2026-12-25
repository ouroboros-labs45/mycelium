"""Memory fission (v0.2 prototype, behind MYCELIUM_FISSION=1). See docs/fission.md."""

import os

from .models import FissionAction, FissionPlan, FissionReport, FissionRule, FissionSide, Placement, Selector


def fission_enabled() -> bool:
    return os.environ.get("MYCELIUM_FISSION") == "1"


__all__ = ["FissionAction", "FissionPlan", "FissionReport", "FissionRule", "FissionSide", "Placement", "Selector",
           "fission_enabled"]
