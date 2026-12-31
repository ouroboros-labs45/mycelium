"""Cell runtimes. RUNTIMES maps the persisted ``kind`` to the implementation (restart-safe)."""

from .base import BaseCell
from .work_queue import WorkQueue
from .council import Council
from .dept_head import DeptHead
from .orchestrator import Orchestrator
from .payout_reconciler import PayoutReconciler, reconcile_statement
from .prep_forecaster import PrepForecaster
from .procurement_haggler import ProcurementHaggler
from .dubai_compliance import DubaiCompliance
from .hotels_desk import HotelsDesk
from .ratings_sleuth import RatingsSleuth
from .seasonal_sales import SeasonalSales
from .udhaar import Udhaar
from .visa_desk import VisaDesk

RUNTIMES: dict[str, type[BaseCell]] = {c.kind: c for c in (WorkQueue, Udhaar, RatingsSleuth, Orchestrator, PayoutReconciler, PrepForecaster, Council,
                                                                  ProcurementHaggler, DeptHead, DubaiCompliance, VisaDesk, HotelsDesk,
                                                                  SeasonalSales)}

__all__ = ["RUNTIMES", "DubaiCompliance", "BaseCell", "Council", "DeptHead", "HotelsDesk", "ProcurementHaggler", "Orchestrator", "PayoutReconciler", "PrepForecaster", "RatingsSleuth", "SeasonalSales", "Udhaar", "VisaDesk", "reconcile_statement"]
