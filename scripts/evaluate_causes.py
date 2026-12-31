"""Does the delay trace find a planted starting step? Simulated logs only. Run with PYTHONPATH=backend."""
import json
import random
from collections import Counter
from datetime import date, timedelta

from mycelium.causes import CaseLog, trace

STEPS = ["Supplier parts", "Production", "Dispatch", "Payment"]
LOGS, CASES = 200, 30


def log(rng, origin, early_slips):
    """Delay enters mostly at ``origin`` and carries forward. With ``early_slips``, the first step often runs a
    day or two late but the next step catches up, so the first late step is a decoy."""
    rows = ["case,step,due,done"]
    for case in range(CASES):
        late = 0
        for i, step in enumerate(STEPS):
            due = date(2026, 9, 1) + timedelta(days=case + 7 * i)
            if early_slips and i == 1:
                late = 0
            if early_slips and i == 0 and rng.random() < .6:
                late += rng.randint(1, 2)
            if i == origin and rng.random() < .45:
                late += rng.randint(3, 8)
            elif rng.random() < .1:
                late += rng.randint(1, 3)
            elif late and rng.random() < .25:
                late = max(0, late - rng.randint(1, 3))
            rows.append(f"J{case},{step},{due},{due + timedelta(days=late)}")
    return "\n".join(rows)


def unrelated(rng):
    rows = ["case,step,due,done"]
    for case in range(CASES + 10):
        for i, step in enumerate(STEPS):
            due = date(2026, 9, 1) + timedelta(days=case + 7 * i)
            rows.append(f"J{case},{step},{due},{due + timedelta(days=rng.choice([0, 0, 0, 2, 4]))}")
    return "\n".join(rows)


def first_late(csv):
    """Simple rule: the step where cases that ended late were first late."""
    cases = {}
    for row in csv.splitlines()[1:]:
        case, step, due, done = row.split(",")
        cases.setdefault(case, []).append((step, done > due))
    return Counter(next(s for s, late in c if late) for c in cases.values() if c[-1][1]).most_common(1)[0][0]


def evaluate():
    out = {}
    for name, early in (("delay carries forward", False), ("early slips that are recovered", True)):
        rng, r = random.Random(41), Counter()
        for k in range(LOGS):
            origin = 1 + k % 3 if early else k % 4
            csv, want = log(rng, origin, early), STEPS[origin]
            got = trace(CaseLog(csv=csv))
            r["trace_correct"] += got.first_step == want
            r["trace_wrong"] += got.first_step not in (None, want)
            r["trace_declined"] += got.first_step is None
            r["most_often_late_correct"] += got.most_often_late == want
            r["first_late_step_correct"] += first_late(csv) == want
        out[name] = {"logs": LOGS, **r}
    rng = random.Random(43)
    out["unrelated steps"] = {"logs": LOGS, "any_false_follows": sum(
        any(h.verdict == "follows" for h in trace(CaseLog(csv=unrelated(rng))).handoffs) for _ in range(LOGS))}
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
