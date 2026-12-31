"""Owner-defined work streams. Route by queue identity, independent of industry."""
import json
from datetime import date

from ..contracts.common import new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from .base import BaseCell


class WorkQueue(BaseCell):
    kind = "work_queue"
    task_prefixes = ("work.review",)

    @classmethod
    def matches_spec(cls, spec, task):
        return spec["id"] == task.payload.get("queue_id") and super().matches_spec(spec, task)

    def accepts(self, task):
        return task.payload.get("queue_id") == self.cell.id

    async def handle(self, task, ctx):
        source = self.read_input(task, ctx, "work_memory_id", self.cell.partition_id)
        row = json.loads(source.content)
        if source.kind != "work_item" or row["queue_id"] != self.cell.id:
            raise ValueError("This record belongs to a different work queue.")
        due = row["due"]
        if due:
            days = (date.fromisoformat(due) - ctx.now().date()).days
            timing = f"{-days} days overdue" if days < 0 else ("Due today" if not days else f"Due in {days} days")
        else:
            timing = "No deadline supplied"
        rationale = f"{row['queue']} · {timing}. Approval records your decision only."
        if brief := row.get("brief"):
            rationale += f" From your description: “{brief['evidence']}”. Suggested measure: {brief['metric']}."
            if brief["context"]:
                rationale += f" Owner note: {brief['context']}"
        return [DecisionRecord(
            id=new_id("dec"), company_id=self.cell.company_id, cell_id=self.cell.id,
            partition_id=self.cell.partition_id, decision_type="work.review", capability="work.review",
            proposed_action=ProposedAction(
                kind="work.review", capability="work.review", target_partition=self.cell.partition_id,
                params={**row, "timing": timing}, draft=row["action"]),
            rationale=rationale,
            evidence_memory_ids=[source.id], created_at=ctx.now())]
