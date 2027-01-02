"""Regenerate ui/src/next/data/samples/{vendor,repair,distributor}.json from the engine.

Run:   cd backend && PYTHONPATH=. python ../scripts/next/redesign_samples.py   (`python` from the project venv)
Check: add --check to exit 1 (and list the files) if anything would change, without writing.
"""
import json, os, pathlib, sys

os.environ["MYCELIUM_MODEL_PROVIDER"] = "off"  # the bundles are static: never depend on a key in the shell

from fastapi.encoders import jsonable_encoder

from mycelium.next.api import DraftIn, Session, _business, create_next_app
from mycelium.next.rewind import rewind
from mycelium.next.views import finding_uid
from mycelium.next.work import group_jobs

OUT = pathlib.Path(__file__).resolve().parents[2] / "ui" / "src" / "next" / "data" / "samples"

# A MADE-UP SAMPLE RUN: nobody really made these corrections. Six verdicts are played in, in this order, on each
# made-up business so the Team screen can show a split being proposed. Each entry is (job id, verdict, reason, edit).
# An edit is applied to the draft as it stands after the earlier corrections:
#   ("drop", start)  remove the line beginning with `start`
#   ("greet", word)  swap the opening "Hi" for `word`
SHORT = "Keep first reminders short — drop the closing warning."
WITHIN = ("drop", "Please settle it within")
LAST = ("drop", "The last ")
FROM_NOW = ("drop", "From now on")


def greet(word):
    return f"Open with '{word}' instead of 'Hi'.", ("greet", word)


SCRIPT = {
    "vendor": [
        ("fee|PesaPoa", "approve", "", None),
        ("paid_late|Lydia Muthoni", "approve", "", None),
        ("paid_late|Grace Wambui", "approve", "", None),
        ("paid_late|Juma Otieno", "edit", SHORT, LAST),
        ("unpaid_in|Brian Mutua", "edit", SHORT, WITHIN),
        ("unpaid_in|Mercy Naliaka", "edit", *greet("Jambo")),
    ],
    "repair": [
        ("fee|TapGulf", "approve", "", None),
        ("paid_late|Samira Khoury", "approve", "", None),
        ("paid_late|Huda Al-Hashimi", "approve", "", None),
        ("paid_late|Nadia Al-Mansoor", "edit", SHORT, LAST),
        ("paid_late|Amira Suleiman", "edit", SHORT, FROM_NOW),
        ("paid_late|Yusuf Dar", "edit", *greet("Salaam")),
    ],
    "distributor": [
        ("fee|Northway Freight", "approve", "", None),
        ("paid_late|Station Grocers", "approve", "", None),
        ("paid_late|Lantern Grocers", "approve", "", None),
        ("paid_late|Meadowbrook Mini-Mart", "edit", SHORT, LAST),
        ("paid_late|Riverside Grocers", "edit", SHORT, FROM_NOW),
        ("paid_late|Highfield Mini-Mart", "edit", *greet("Hello")),
    ],
}

# The engine functions behind the API routes, called directly (no HTTP).
ROUTES = {r.path: r.endpoint for r in create_next_app().routes}

CORRECTION_KEYS = ("job_id", "kind", "helper", "who", "branch", "verdict", "draft", "final", "reason")
REWIND_KEYS = ("as_of", "business", "checked", "clean", "totals", "headline", "top", "findings", "catches")
WORK_KEYS = ("jobs_total", "judged", "done", "as_of", "drafts", "first_helper", "last_correction", "ladders", "lessons")
GROW_KEYS = ("helpers", "scores", "proposals", "splits", "ladders")


# The bundles are a slimmed copy of the route results, in the shape ui/src/next/data/types.ts reads: source rows
# are referenced by id or file:line instead of being repeated inside every finding and draft.
BUSINESS_KEYS = ("name", "kind", "direction", "rows", "currency", "date_style", "agreed_rate", "skipped_count")
CATCH_KEYS = ("id", "uid", "path", "finding_uid", "kind", "helper", "who", "branch", "item", "ref", "money", "currency",
              "days", "promised", "arrived", "still_open", "expected_fee", "charged_fee", "rate", "line", "sum_text")
DRAFT_KEYS = ("uid", "path", "finding_uid", "helper_uid", "job", "channel", "to", "text", "action", "level",
              "level_name", "would", "watch_only", "writer", "changed_by", "changes", "sum_text")


def pick(d, keys):
    return {k: d[k] for k in keys}


def slim_rewind(rw):
    out = pick(rw, REWIND_KEYS)
    out["business"] = [pick(f, BUSINESS_KEYS) for f in out["business"]]
    out["catches"] = [{**pick(c, CATCH_KEYS), "file": c["source"]["file"], "line_no": c["source"]["line"]}
                      for c in out["catches"]]
    out["findings"] = [{**{k: v for k, v in f.items() if k != "rows"}, "row_uids": [r["uid"] for r in f["rows"]]}
                       for f in out["findings"]]
    return out


def slim_work(session, top):
    """The /work result, plus a draft for any top-3 finding that is not among the first drafts it returns."""
    out = pick(ROUTES["/work"](session), WORK_KEYS)
    have = {d["finding_uid"] for d in out["drafts"]}
    missing = [u for u in top if u not in have]
    if missing:
        biz, _meta = _business(session)
        jobs = group_jobs(rewind(biz).catches, session.splits)
        judged = {c.job_id for c in session.corrections}
        for uid in missing:
            job = next((j for j in jobs if finding_uid(j.kind, j.who) == uid and j.id not in judged), None)
            if job:
                out["drafts"].append(ROUTES["/draft"](DraftIn(**session.model_dump(), job_id=job.id)))
    out["drafts"] = [{**pick(d, DRAFT_KEYS), "source_uids": [r["uid"] for r in d["sources"]]} for d in out["drafts"]]
    return out


def apply(text, edit):
    if edit is None:
        return text
    op, arg = edit
    if op == "greet":
        assert text.startswith("Hi "), f"draft no longer opens with 'Hi': {text[:40]!r}"
        return arg + text[2:]
    lines = text.split("\n")
    kept = [x for x in lines if not x.startswith(arg)]
    assert len(kept) == len(lines) - 1, f"expected one line starting {arg!r} in {text!r}"
    return "\n".join(kept)


def corrections_for(sid, owner):
    out = []
    for job_id, verdict, reason, edit in SCRIPT[sid]:
        d = ROUTES["/draft"](DraftIn(sample=sid, owner=owner, corrections=out, job_id=job_id))
        job = d["job"]
        out.append(pick({**job, "job_id": job_id, "verdict": verdict, "draft": d["text"],
                         "final": apply(d["text"], edit), "reason": reason}, CORRECTION_KEYS))
    return out


def bundle(sid):
    meta = ROUTES["/samples/{sid}"](sid)["meta"]
    # Drafts are signed with the made-up business's own name, never an invented person (the live UI does the same).
    owner = meta["name"]
    base = Session(sample=sid, owner=owner)
    corrections = corrections_for(sid, owner)
    before = Session(sample=sid, owner=owner, corrections=corrections)
    grow_before = ROUTES["/grow"](before)
    proposal = grow_before["proposals"][0]  # the owner says yes to the first proposed split
    split = pick(proposal, ("key", "parent", "dim", "value", "name"))
    if proposal["kind"]:
        split["kind"] = proposal["kind"]
    after = Session(sample=sid, owner=owner, corrections=corrections, splits=[split])
    rw = slim_rewind(ROUTES["/rewind"](base))
    dream = ROUTES["/dream"](base)
    return {
        "status": ROUTES["/status"](),
        "meta": meta,
        "rewind": rw,
        "brief": dream["brief"],
        "dream_meta": pick(dream, ("seed", "runs")),
        "session_corrections": corrections,
        "work_before_split": slim_work(before, rw["top"]),
        "work_after_split": slim_work(after, rw["top"]),
        "grow_before_split": pick(grow_before, GROW_KEYS),
        "grow_after_split": pick(ROUTES["/grow"](after), GROW_KEYS),
        "inbox_mode": ROUTES["/inbox"](base)["mode"],
    }


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for sid in SCRIPT:
        path = OUT / f"{sid}.json"
        # jsonable_encoder is what FastAPI applies to a route's result (dates become strings).
        new = json.dumps(jsonable_encoder(bundle(sid)), separators=(",", ":"), ensure_ascii=False).encode()
        if path.is_file() and path.read_bytes() == new:
            print(f"{path.name}: unchanged")
            continue
        stale.append(path)
        if not check:
            path.write_bytes(new)
        print(f"{path.name}: {'would change' if check else 'rewritten'}")
    if check and stale:
        print("Out of date:", *stale, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
