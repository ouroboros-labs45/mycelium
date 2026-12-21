"""The synthetic ground-truth trap: the sim and the ground truth must never share code."""

import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "mycelium"
PAT = {"world": re.compile(r"^\s*(from|import)\s+(mycelium\.groundtruth|\.\.groundtruth)\b", re.M),
       "groundtruth": re.compile(r"^\s*(from|import)\s+(mycelium\.world|\.\.world)\b", re.M)}


def test_world_and_groundtruth_do_not_import_each_other():
    for pkg, pat in PAT.items():
        for f in (PKG / pkg).rglob("*.py"):
            assert not pat.search(f.read_text()), f"{f} crosses the sim/ground-truth boundary"
