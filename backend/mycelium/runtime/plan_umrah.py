"""Day-0 cells for the Umrah operator seed (Noor Umrah Tours, SYNTHETIC)."""

from __future__ import annotations

from ..contracts.cell import CellRole
from ..domain.umrah import ASSIST_CAPABILITY, NEGOTIATE_CAPABILITY, ROOMING_CAPABILITY
from .bootstrap import plan

UMRAH_COMPANY_ID = "co_umrah_demo"


@plan(UMRAH_COMPANY_ID)
def _umrah(org, orch) -> None:
    if "cell_visa_desk" not in org.cells:
        org.spawn_cell("visa_desk", name="Visa Desk", role=CellRole.WORKER, partition_id="dept:ops",
                       parent_id=orch.id, cell_id="cell_visa_desk",
                       capabilities=["visa.check_documents", "visa.request_documents", "visa.submit_application"])
    if "cell_hotels_desk" not in org.cells:  # after a SPLIT it lives on as a dept head
        org.spawn_cell("hotels_desk", name="Hotels Desk", role=CellRole.WORKER, partition_id="dept:ops",
                       parent_id=orch.id, cell_id="cell_hotels_desk",
                       capabilities=[NEGOTIATE_CAPABILITY, ROOMING_CAPABILITY, ASSIST_CAPABILITY])
    if "cell_seasonal_sales" not in org.cells:
        org.spawn_cell("seasonal_sales", name="Seasonal Sales", role=CellRole.WORKER, partition_id="dept:sales",
                       parent_id=orch.id, cell_id="cell_seasonal_sales",
                       capabilities=["sales.send_quote", "sales.refund"])
