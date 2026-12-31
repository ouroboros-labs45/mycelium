"""How well plain owner wording is understood. PYTHONPATH=backend python scripts/evaluate_owner_words.py [tune|held_out]"""
import json
import sys
from pathlib import Path

from mycelium.business import Brief, understand

SETS = json.loads(Path(__file__).with_name("owner_sentences.json").read_text())


def score(name):
    hits = extra = missed = exact = 0
    errors = []
    for text, labels in SETS[name]:
        found, expected = {s.queue for s in understand(Brief(description=text)).suggestions}, set(labels)
        hits, extra, missed = hits + len(found & expected), extra + len(found - expected), missed + len(expected - found)
        exact += found == expected
        if found != expected:
            errors.append(dict(text=text, expected=labels, found=sorted(found)))
    return dict(cases=len(SETS[name]), exact=exact, correct=hits, extra=extra, missed=missed, errors=errors)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in SETS] or ["tune", "held_out"]
    out = {n: score(n) for n in names}
    if "--summary" in sys.argv:
        out = {n: {k: v for k, v in r.items() if k != "errors"} for n, r in out.items()}
    print(json.dumps(out, indent=1))
