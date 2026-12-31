"""Owner brief -> inspectable hypotheses. Analysis never creates a company or task."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .causes import Link, link_up, start_here, stated_links


class Brief(BaseModel):
    description: str = Field(min_length=1, max_length=2400, pattern=r"\S")


class Request(BaseModel):
    """Only the owner's selections travel with the initial blueprint."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    queue: str = Field(min_length=1, max_length=60)
    action: str = Field(min_length=1, max_length=500)
    evidence: str = Field(min_length=1, max_length=2400)
    metric: str = Field(min_length=1, max_length=200)
    context: str = Field(default="", max_length=300)
    method: Literal["phrase", "similarity", "owner"]


class Suggestion(Request):
    question: str


class Observation(BaseModel):
    category: str
    evidence: str
    count: int | None = None


class StartHere(BaseModel):
    queue: str
    may_affect: list[str]


class Understanding(BaseModel):
    observations: list[Observation]
    questions: list[str]
    suggestions: list[Suggestion]
    links: list[Link] = []
    start_here: StartHere | None = None
    engine: Literal["rules", "rules + MiniLM"]


@dataclass(frozen=True)
class Process:
    queue: str
    pattern: str
    example: str
    action: str
    metric: str
    question: str


PROCESSES = (
    Process("Delivery", r"(?:late|missed|delayed) (?:deliveries|delivery|shipments?|dispatch)|(?:deliveries|delivery|shipments?|orders?) (?:are |arrive |arriving |often )?(?:late|delayed|delays)|delivery delays?|(?:packages?|shipments?|orders?|deliveries) (?:arrive |are |run )?behind schedule",
            "Shipments reach customers after the promised delivery date.",
            "Compare promised and actual delivery dates for recent orders. Flag the first handoff that slipped.",
            "On-time delivery rate = orders delivered by promise date ÷ delivered orders with a promise date",
            "Where are promised and actual dates recorded?"),
    Process("Receivables", r"(?:overdue|unpaid|outstanding|late) (?:customer )?(?:invoices?|payments?|receivables)|(?:invoices?|payments?) (?:are |remain |still )?(?:overdue|unpaid|late|delayed)|(?:clients?|customers?|buyers?) (?:often )?pay late|slow collections?|(?:customers?|clients?|buyers?) (?:pay|settle) (?:their )?(?:bills?|invoices?) (?:days |weeks |months )?(?:past|after) (?:the )?due date",
            "Customers have not paid us by the invoice due date.",
            "Check overdue customer invoices against receipts. Separate disputes and partial payments before any follow-up.",
            "Overdue balance = sum of unpaid customer balances past their due dates, per currency",
            "Are these invoices owed to you? Which ledger shows payments and disputes?"),
    Process("Resource use", r"(?:material|fabric|food|raw material|inventory|excessive) wast(?:e|age)|wast(?:e|ing) (?:too much )?(?:material|fabric|food)|high scrap|spoilage",
            "We throw away too much raw material during production.",
            "Review the last batch and identify the step with the most discarded material.",
            "Waste rate = discarded quantity ÷ input quantity in the same unit",
            "What unit do you use for inputs and waste?"),
    Process("Scheduling", r"no[- ]shows?|missed (?:appointments?|sessions?|bookings?)|double[- ]book(?:ed|ings?)|scheduling conflicts?",
            "People book appointments but fail to turn up.",
            "Compare recent bookings with attendance. Separate cancellations from missed appointments.",
            "No-show rate = missed bookings ÷ bookings due, excluding cancellations",
            "How do you record attendance and cancellations?"),
    Process("Inventory", r"stock[- ]?outs?|out of stock|run(?:ning)? out of|inventory shortages?|stock shortages?",
            "We keep running out of items customers need.",
            "Identify items unavailable when requested and compare replenishment dates with demand.",
            "Stockout rate = requests blocked by missing stock ÷ total item requests",
            "Which items and locations run short most often?"),
    Process("Supplier coordination", r"(?:vendor|supplier) delays?|(?:suppliers?|vendors?) (?:are |deliver |arrive )?late|late (?:suppliers?|vendors?)",
            "Our vendors miss their promised supply deadlines.",
            "Compare supplier commitments with receipt dates and flag open dependencies.",
            "Late receipt rate = late receipts ÷ receipts with agreed dates",
            "Where can you check purchase commitments against receipts?"),
    Process("Quality", r"defects?|rework|failed inspections?|quality (?:issues?|problems?)|high returns?",
            "We have to redo work because it fails inspection.",
            "Group recent failures by cause and identify where the most common one could be caught earlier.",
            "First-pass yield = items accepted without rework ÷ items inspected",
            "What counts as passing on the first attempt?"),
    Process("Project delivery", r"miss(?:ed|ing) deadlines?|project delays?|late projects?|delayed projects?|scope creep|missed milestones?",
            "Project milestones keep slipping beyond the agreed deadline.",
            "List overdue milestones and identify the dependency blocking each one.",
            "Milestone completion rate = milestones completed on time ÷ milestones due",
            "Which commitments have agreed deadlines?"),
    Process("Customer support", r"slow (?:responses?|replies)|unanswered (?:tickets?|messages?|queries)|ticket backlog|customer complaints?",
            "Customer requests sit unanswered in our support inbox.",
            "Review open customer requests by age and flag the oldest unanswered thread.",
            "First response time = median time from request to first human reply",
            "Which channels receive requests and what response time do you promise?"),
    Process("Sales follow-up", r"lost leads?|missed follow[- ]?ups?|low conversion|leads? (?:go cold|slip through|are ignored)|poor conversion",
            "Prospects lose interest because we forget to follow up.",
            "Find open opportunities without a next step and check who owns each one.",
            "Follow-up coverage = open opportunities with a dated next step ÷ open opportunities",
            "Where do you track prospects and next steps?"),
    Process("Staffing", r"understaffed|staff shortages?|unfilled shifts?|shift gaps?|short[- ]staffed",
            "There are not enough people to cover scheduled shifts.",
            "Compare the upcoming roster with required coverage and flag uncovered shifts.",
            "Coverage = staffed shifts ÷ required shifts",
            "Which roles and shifts need minimum coverage?"),
    Process("Retention", r"customer churn|high churn|losing (?:clients|customers|subscribers)|low retention|subscription cancellations?",
            "Subscribers cancel instead of renewing their memberships.",
            "Review recent cancellations and group stated reasons without guessing missing ones.",
            "Customer churn = starting customers lost during period ÷ customers at period start",
            "What period and customer definition should count for renewal?"),
)

NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
UNITS = {"people": "employees", "staff": "employees", "workers": "employees", "vendors": "suppliers"}
COUNT = re.compile(r"(?<![\w.,–-])(" + "|".join(NUMBERS) +
                   r"|\d{1,3}(?:,\d{3})+|\d{1,8})\s+(employees?|people|staff|workers?|warehouses?|suppliers?|vendors?|branches|locations?|clients?|customers?|stores?|sites?|vehicles?|teams?)\b", re.I)
FACETS = {
    "Offering": r"\b(?:make|build|manufacture|manufacturing|sell|repair|provide|offer|produce|teach|design|deliver|run|operate)\b",
    "Customers": r"\b(?:serve|clients?|customers?|buyers?|subscribers?|patients?|students?|sell to|(?:make|build|design|produce|provide|repair|manufacture) [^.!?]{1,80} for [a-z]+)\b",
    "Revenue": r"\b(?:charge|subscriptions?|revenue|fees?|earn|bill|paid per)\b",
    "Costs": r"\b(?:costs?|spend|expenses?|rent|payroll)\b",
    "Workflow": r"\b(?:then|after|before|handoff|process|workflow|from .+ to)\b",
}
NEGATIVE = re.compile(r"\b(?:no(?![- ]shows?)|never|without|not|don['’]t|doesn['’]t|resolved|fixed|solved|used to|hypothetical|if|might|avoid|prevent|example|ignore)\b", re.I)


# Similar topics can express opposite outcomes. Contrast each candidate with a
# healthy example from the same process before suggesting a review.
HEALTHY = {
    "Delivery": "Orders reach customers on time or ahead of the promised delivery date.",
    "Receivables": "Our customers pay their invoices on time.",
    "Resource use": "All raw material is used efficiently in production.",
    "Scheduling": "Everyone attends their scheduled appointments.",
    "Inventory": "The items our customers need are always available.",
    "Supplier coordination": "Our suppliers meet their promised deadlines.",
    "Quality": "Our work passes inspection the first time.",
    "Project delivery": "Projects finish before the agreed deadline.",
    "Customer support": "We answer every customer request promptly.",
    "Sales follow-up": "We follow up with every prospect.",
    "Staffing": "Every scheduled shift has enough people.",
    "Retention": "Subscribers renew their memberships.",
}


@lru_cache(maxsize=1)
def _encoder(directory):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    if not all((Path(directory) / name).is_file() for name in ("tokenizer.json", "model.onnx")):
        raise FileNotFoundError(directory)
    tokenizer = Tokenizer.from_file(str(Path(directory) / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(Path(directory) / "model.onnx"), options, providers=["CPUExecutionProvider"])

    def encode(texts):
        tokens = tokenizer.encode_batch(texts)
        ids = np.array([t.ids for t in tokens], dtype=np.int64)
        mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
        hidden = session.run(None, dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids)))[0]
        vectors = (hidden * mask[:, :, None]).sum(axis=1)
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)

    problems = encode([p.example for p in PROCESSES])
    healthy = encode([HEALTHY[p.queue] for p in PROCESSES])

    def compare(texts):
        vectors = encode(texts)
        return zip(vectors @ problems.T, vectors @ healthy.T)

    return compare


def _named(text: str) -> list[str]:
    """Teams whose problem is named in ``text``, in reading order."""
    hits = [(m.start(), p.queue) for p in PROCESSES if (m := re.search(r"\b(?:" + p.pattern + r")\b", text, re.I))]
    return [queue for _, queue in sorted(hits)]


def understand(brief: Brief) -> Understanding:
    text = brief.description
    facts, questions, suggestions = [], [], {}
    counts = {}
    for match in COUNT.finditer(text):
        prefix = text[max(0, match.start() - 35):match.start()]
        if re.search(r"(?:(?:between|from) \w+ (?:and|to)|not|over|under|about|at least|around|more than|fewer than|\d+\s*[-–])\s*$", prefix, re.I):
            continue
        raw, unit = match.groups()
        unit = unit.lower()
        if unit not in ("people", "staff", "branches"):
            unit = unit.rstrip("s") + "s"
        key = UNITS.get(unit, unit)
        n = NUMBERS.index(raw.lower()) if raw.lower() in NUMBERS else int(raw.replace(",", ""))
        facts.append(Observation(category=key, evidence=match.group(), count=n))
        counts.setdefault(key, set()).add(n)
    for key, values in counts.items():
        if len(values) > 1:
            questions.append(f"Which count for {key} applies today, and to which location?")
    sentences = [s.strip() for s in re.split(r"[.!?;\n]+(?:\s+|$)", text) if s.strip()]
    for category, pattern in FACETS.items():
        excerpt = next((s for s in sentences if re.search(pattern, s, re.I)), None)
        if excerpt:
            facts.append(Observation(category=category, evidence=excerpt))
        elif category in ("Offering", "Customers", "Revenue"):
            questions.append({"Offering": "What do you provide?", "Customers": "Who receives it?",
                              "Revenue": "How is the work paid for or funded?"}[category])

    def propose(p, excerpt, method):
        suggestions.setdefault(p.queue, Suggestion(queue=p.queue, evidence=excerpt, method=method,
                                                    action=p.action, question=p.question, metric=p.metric))

    unmatched = []
    for sentence in sentences:
        matched = False
        for clause in re.split(r"\s+(?:but|however|yet)\s+|,\s+(?=we |our )", sentence, flags=re.I):
            if NEGATIVE.search(clause):
                continue
            if re.search(r"\b(?:we owe|we pay late|we have to pay|we need to pay|we pay our|we haven['’]t paid)\b", clause, re.I):
                # A payable should never trigger customer collections.
                questions.append("Which bills do you owe and when are they due?")
                matched = True
                continue
            hits = []
            for p in PROCESSES:
                match = re.search(r"\b(?:" + p.pattern + r")\b", clause, re.I)
                if match:
                    hits.append((match.start(), p, match.group()))
            for _, process, phrase in sorted(hits, key=lambda item: item[0]):
                matched = True
                propose(process, phrase, "phrase")
        if not matched and not NEGATIVE.search(sentence) and len(sentence.split()) >= 4:
            unmatched.append(sentence)
    directory = os.getenv("MYCELIUM_ENCODER")
    engine = "rules"
    if directory and unmatched:
        try:
            scores = _encoder(directory)(unmatched[:12])
        except Exception:  # ONNX providers and tokenizers expose several native exception types.
            questions.append("Local language model unavailable. Only phrase matches are shown.")
        else:
            engine = "rules + MiniLM"
            for excerpt, (row, healthy) in zip(unmatched, scores):
                second, best = row.argsort()[-2:]
                if row[best] >= .62 and row[best] - max(row[second], healthy[best]) >= .10:
                    propose(PROCESSES[best], excerpt, "similarity")
    if not suggestions:
        # Keep an explicit, unfamiliar problem in the owner's words. No domain guess.
        for sentence in unmatched:
            problem = re.search(r"\b(?:we struggle with|our biggest problem is|we need help with|our bottleneck is)\s+(.{3,300})$", sentence, re.I)
            if problem:
                issue = problem.group(1)
                suggestions["Operations"] = Suggestion(
                    queue="Operations", evidence=problem.group(), method="owner",
                    action=f"Review one recent example of “{issue}”. Identify the blocked step and who can resolve it.",
                    metric="Open cases = reported cases still unresolved at the end of the review period",
                    question="Who handles this work and what counts as resolved?")
                break
    if not suggestions:
        questions.insert(0, "Which recurring handoff, delay or loss should your team review first?")
    links = link_up(list(suggestions), stated_links(sentences, _named, NEGATIVE))
    first = start_here(links)
    return Understanding(observations=facts, questions=list(dict.fromkeys(questions)), suggestions=list(suggestions.values()),
                         links=links, start_here=StartHere(queue=first[0], may_affect=first[1]) if first else None, engine=engine)
