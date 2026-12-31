"""Run both scenarios and compare the findings with the seeded ground truth.

python -m auditor.evaluate            full run with the local model, writes evals/results.json
python -m auditor.evaluate --offline  deterministic checks only, writes nothing
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import glossary, llm, review
from .checks import run_checks

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "evals" / "results.json"
SCENARIOS = {"clean": "Clean translations", "defects": "Seeded defects"}


def load(path):
    return json.loads((SAMPLES / path).read_text(encoding="utf-8"))


def load_guide():
    return (SAMPLES / "style_guide.txt").read_text(encoding="utf-8")


def score(findings, expected):
    got = {(f["key"], f["type"]) for f in findings}
    want = {tuple(e) for e in expected}
    return {
        "seeded": len(want),
        "detected": sorted(got & want),
        "missed": sorted(want - got),
        "false_alarms": sorted(got - want),
    }


def score_glossary(terms):
    truth = load("expected_glossary.json")["approved"]
    want = {(e.casefold(), g.casefold()) for e, g in truth.items()}
    got = {(t["english"].casefold(), t["urdu"].casefold()) for t in terms}
    return {
        "expected": len(want),
        "correct": sorted(got & want),
        "missed": sorted(want - got),
        "wrong": sorted(got - want),
    }


def check_scenario(name):
    source, target = load("source_en.json"), load(f"{name}/ur.json")
    start = time.perf_counter()
    verified = run_checks(source, target)
    seconds = time.perf_counter() - start
    expected = load(f"{name}/expected.json")["verified"]
    return {"verified": verified, "check_ms": round(seconds * 1000, 3), "verified_score": score(verified, expected)}


def review_scenario(name, index, progress=None):
    source, target = load("source_en.json"), load(f"{name}/ur.json")
    start = time.perf_counter()
    result = review.review_catalog(source, target, index, progress=progress)
    result["review_seconds"] = round(time.perf_counter() - start, 1)
    result["advisory_score"] = score(result["advisories"], load(f"{name}/expected.json")["advisory"])
    return result


def build_glossary():
    start = time.perf_counter()
    accepted, rejected = glossary.extract(load_guide())
    return {
        "terms": accepted,
        "rejected": rejected,
        "seconds": round(time.perf_counter() - start, 1),
        "score": score_glossary(accepted),
    }


def main():
    offline = "--offline" in sys.argv
    out = {"model": llm.MODEL, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "scenarios": {}}
    if not offline:
        out["glossary"] = build_glossary()
        print("glossary", json.dumps(out["glossary"]["score"], ensure_ascii=False), out["glossary"]["seconds"], "s")
        index = glossary.GlossaryIndex(out["glossary"]["terms"])
    for name in SCENARIOS:
        row = check_scenario(name)
        print(name, "verified", json.dumps(row["verified_score"]), row["check_ms"], "ms")
        if not offline:
            row |= review_scenario(name, index)
            print(name, "advisory", json.dumps(row["advisory_score"]), row["review_seconds"], "s",
                  "suppressed", len(row["suppressed"]), "errors", len(row["errors"]))
        out["scenarios"][name] = row
    if not offline:
        RESULTS.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
