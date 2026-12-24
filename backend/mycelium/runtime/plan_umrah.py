"""Day-0 cells for the Umrah operator seed (Noor Umrah Tours, SYNTHETIC)."""

from __future__ import annotations

from ..domain.umrah import ASSIST_CAPABILITY, NEGOTIATE_CAPABILITY, ROOMING_CAPABILITY
from .bootstrap import SPECS, plan, spawn_specs

UMRAH_COMPANY_ID = "co_umrah_demo"


UMRAH_SPECS: list[dict] = [
    {"id": "cell_visa_desk", "kind": "visa_desk", "name": "Visa Desk", "partition": "dept:ops",
     "capabilities": ["visa.check_documents", "visa.request_documents", "visa.submit_application"]},
    {"id": "cell_hotels_desk", "kind": "hotels_desk", "name": "Hotels Desk", "partition": "dept:ops",
     "capabilities": [NEGOTIATE_CAPABILITY, ROOMING_CAPABILITY, ASSIST_CAPABILITY]},
    {"id": "cell_seasonal_sales", "kind": "seasonal_sales", "name": "Seasonal Sales", "partition": "dept:sales",
     "capabilities": ["sales.send_quote", "sales.refund"]},
]
SPECS[UMRAH_COMPANY_ID] = UMRAH_SPECS


@plan(UMRAH_COMPANY_ID)
def _umrah(org, orch) -> None:
    spawn_specs(org, orch, UMRAH_SPECS)
