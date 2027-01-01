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
from .owner_words import OWED, SETTLED, mask, problems, unplaced_clauses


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


class Unplaced(BaseModel):
    clause: str
    sentence: str
    reason: str


class Understanding(BaseModel):
    observations: list[Observation]
    questions: list[str]
    suggestions: list[Suggestion]
    links: list[Link] = []
    start_here: StartHere | None = None
    unplaced: list[str] = []         # clauses we could not match, in the owner's words
    unplaced_detail: list[Unplaced] = []  # the same clauses with their sentence and why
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
            "Take the last ten late orders. Next to each, write the first step that slipped.",
            "On-time orders = orders delivered by the promised date ÷ all orders with a promised date",
            "Where do you write down promised and actual dates?"),
    Process("Getting paid", r"(?:overdue|unpaid|outstanding|late) (?:customer )?(?:invoices?|payments?|receivables)|(?:invoices?|payments?) (?:are |remain |still )?(?:overdue|unpaid|late|delayed)|(?:clients?|customers?|buyers?) (?:often )?pay late|slow collections?|(?:customers?|clients?|buyers?) (?:pay|settle) (?:their )?(?:bills?|invoices?) (?:days |weeks |months )?(?:past|after) (?:the )?due date",
            "Customers have not paid us by the invoice due date.",
            "List who owes you, how much and since when. Mark any bill the customer disputes before anyone chases it.",
            "Money overdue = total of customer bills past their due date",
            "Where do you keep track of who has paid?"),
    Process("Waste", r"(?:material|fabric|food|raw material|inventory|excessive) wast(?:e|age)|wast(?:e|ing) (?:too much )?(?:material|fabric|food)|high scrap|spoilage",
            "We throw away too much raw material during production.",
            "Weigh or count what gets thrown away for one week. Note which step it came from.",
            "Waste = amount thrown away ÷ amount bought, in the same unit",
            "What do you throw away most, and how do you measure it?"),
    Process("Bookings", r"no[- ]shows?|missed (?:appointments?|sessions?|bookings?)|double[- ]book(?:ed|ings?)|scheduling conflicts?",
            "People book appointments but fail to turn up.",
            "Go through last month's bookings. Mark each one as came, cancelled or did not turn up.",
            "No-shows = missed bookings ÷ all bookings that were not cancelled",
            "Where do you note who turned up?"),
    Process("Stock", r"stock[- ]?outs?|out of stock|run(?:ning)? out of(?! (?:time|money|cash|patience|space|room))|inventory shortages?|stock shortages?",
            "We keep running out of items customers need.",
            "List every item you ran out of this month. Next to each, write when it was last ordered.",
            "Lost to empty shelves = requests you could not fill ÷ all requests for that item",
            "Which items run out most often?"),
    Process("Suppliers", r"(?:vendor|supplier) delays?|(?:suppliers?|vendors?) (?:are |deliver |arrive )?late|late (?:suppliers?|vendors?)",
            "Our vendors miss their promised supply deadlines.",
            "Write down the last ten supplier orders with the date promised and the date it came. Mark who slips most.",
            "Late supplies = supplier orders that came late ÷ all supplier orders with an agreed date",
            "Where do you note what was ordered and when it came?"),
    Process("Quality", r"defects?|rework|failed inspections?|quality (?:issues?|problems?)|high returns?",
            "We have to redo work because it fails inspection.",
            "List the last ten things that had to be redone or came back. Group them by what went wrong.",
            "Right first time = jobs that needed no fixing ÷ all jobs checked",
            "Who checks the work before it leaves?"),
    Process("Deadlines", r"miss(?:ed|ing) deadlines?|project delays?|late projects?|delayed projects?|scope creep|missed milestones?",
            "Project milestones keep slipping beyond the agreed deadline.",
            "List every job that is running late. Next to each, write the one thing it is waiting for.",
            "Finished on time = jobs finished by the agreed date ÷ all jobs due",
            "Which jobs have an agreed finish date?"),
    Process("Customer replies", r"slow (?:responses?|replies)|unanswered (?:tickets?|messages?|queries)|ticket backlog|customer complaints?",
            "Customer requests sit unanswered in our support inbox.",
            "List every customer message still waiting for a reply, oldest first.",
            "Reply time = the middle value of hours from a message arriving to the first reply",
            "Where do messages come in, and how fast do you want to reply?"),
    Process("Follow-ups", r"lost leads?|missed follow[- ]?ups?|low conversion|leads? (?:go cold|slip through|are ignored)|poor conversion",
            "Prospects lose interest because we forget to follow up.",
            "List everyone who asked for a price and has not heard from you since. Put a name next to each.",
            "Followed up = enquiries with a next step and a date ÷ all open enquiries",
            "Where do you write down new enquiries?"),
    Process("Staffing", r"understaffed|staff shortages?|unfilled shifts?|shift gaps?|short[- ]staffed",
            "There are not enough people to cover scheduled shifts.",
            "Look at next week's roster. Mark every shift without enough people.",
            "Shifts covered = shifts with enough people ÷ all shifts",
            "Which shifts or roles are hardest to fill?"),
    Process("Keeping customers", r"customer churn|high churn|losing (?:clients|customers|subscribers)|low retention|subscription cancellations?",
            "Subscribers cancel instead of renewing their memberships.",
            "List the customers who stopped coming in the last three months. Write the reason only where they told you.",
            "Customers lost = regulars who stopped ÷ regulars at the start of the month",
            "How often does a regular customer normally come back?"),
    # The three problems owners report most, per the Fed Small Business Credit Survey (see docs/research).
    Process("Costs", r"(?:rising|high|higher|increasing) (?:costs?|prices?|rent|wages)|cost increases?|(?:low|thin|shrinking) margins?",
            "Our ingredients cost more every month and there is little profit left.",
            "Take your five best sellers. Write down today's cost and price for each and flag any that no longer pays its way.",
            "Kept from each sale = (price − what it costs you) ÷ price, for each item",
            "Which costs moved most, and when did you last change prices?"),
    Process("Finding customers", r"(?:low|slow|falling|declining) (?:sales|footfall|bookings)|not enough (?:customers|clients|orders|sales)",
            "Too few new people come through the door.",
            "List the last ten new customers and how each one found you. Pick the source worth repeating.",
            "New customers per week = people buying from you for the first time",
            "How do most new customers find you today?"),
    Process("Cash", r"cash[- ]?flow (?:problems?|issues?|gaps?)|cash shortages?",
            "Some weeks there is not enough in the bank to pay the bills.",
            "List money due in and bills due out for the next four weeks. Flag the first week that falls short.",
            "Lowest weekly balance = opening cash + money due in − bills due out, for each of the next four weeks",
            "Which bills cannot move, and which customer payments are certain?"),
    Process("Paperwork", r"(?:too much|manual) (?:paperwork|admin|data entry)",
            "I lose my evenings to typing the same details into forms.",
            "Write down every form and list filled in last week. Mark the details that were typed more than once.",
            "Admin hours per week = time spent on records, forms and invoices",
            "Which record do you copy by hand most often?"),
)

BY_NAME = {p.queue: p for p in PROCESSES}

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
    "Getting paid": "Our customers pay their invoices on time.",
    "Waste": "All raw material is used efficiently in production.",
    "Bookings": "Everyone attends their scheduled appointments.",
    "Stock": "The items our customers need are always available.",
    "Suppliers": "Our suppliers meet their promised deadlines.",
    "Quality": "Our work passes inspection the first time.",
    "Deadlines": "Projects finish before the agreed deadline.",
    "Customer replies": "We answer every customer request promptly.",
    "Follow-ups": "We follow up with every prospect.",
    "Staffing": "Every scheduled shift has enough people.",
    "Keeping customers": "Subscribers renew their memberships.",
    "Costs": "Every item we sell makes a healthy profit.",
    "Finding customers": "New customers find us every day.",
    "Cash": "There is always enough cash to pay the bills.",
    "Paperwork": "Our records are filled in automatically.",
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


def _find(sentence: str) -> list[tuple[int, str, str]]:
    """(position, team, the owner's words) for each problem in a sentence, in reading order."""
    everyday, hits, start = problems(sentence), [], 0
    plain = mask(sentence)
    for cut in [*re.finditer(r"\s+(?:but|however|yet)\s+|,\s+(?=we |our )", sentence, re.I), None]:
        end = cut.start() if cut else len(sentence)
        clause = plain[start:end]
        if not any(r.search(clause) for r in (NEGATIVE, SETTLED, OWED)):
            for p in PROCESSES:
                if m := re.search(r"\b(?:" + p.pattern + r")\b", clause, re.I):
                    a, b = start + m.start(), start + m.end()
                    # "Supplier deliveries are late" is about the supplier, not our own deliveries.
                    if not any(a < y and x < b and team != p.queue for x, y, team, _ in everyday):
                        fuller = next((w for _, _, team, w in everyday if team == p.queue and sentence[a:b] in w), "")
                        hits.append((a, p.queue, fuller or sentence[a:b]))
        start = cut.end() if cut else end
    named = {team for _, team, _ in hits}
    return sorted(hits + [(a, team, words) for a, _, team, words in everyday if team not in named])


def _named(text: str) -> list[str]:
    """Teams whose problem is named in ``text``, in reading order."""
    return [team for _, team, _ in _find(text)]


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

    def propose(p, excerpt, method):
        suggestions.setdefault(p.queue, Suggestion(queue=p.queue, evidence=excerpt, method=method,
                                                    action=p.action, question=p.question, metric=p.metric))

    unmatched = []
    for sentence in sentences:
        found = _find(sentence)
        for _, team, words in found:
            propose(BY_NAME[team], words, "phrase")
        if OWED.search(sentence) and not found:
            # A payable should never trigger customer collections.
            questions.append("Which bills do you owe and when are they due?")
        elif not found and not NEGATIVE.search(sentence) and len(sentence.split()) >= 4:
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
    used = {s.evidence for s in suggestions.values()}
    lost, seen = [], set()
    for s in sentences:
        for clause, reason in unplaced_clauses(s, [a for a, _, _ in _find(s)]):
            if clause not in seen:
                seen.add(clause)
                lost.append(Unplaced(clause=clause, sentence=s, reason=reason))
    lost = lost[:20]
    if not suggestions and not lost:
        questions.insert(0, "Which recurring handoff, delay or loss should your team review first?")
    links = link_up(list(suggestions), stated_links(sentences, _named, SETTLED))
    first = start_here(links)
    return Understanding(observations=facts, questions=list(dict.fromkeys(questions)), suggestions=list(suggestions.values()),
                         links=links, start_here=StartHere(queue=first[0], may_affect=first[1]) if first else None,
                         unplaced=[u.clause for u in lost], unplaced_detail=lost, engine=engine)
