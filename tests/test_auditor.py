"""Offline tests: the model is always replaced by a stub."""
import json
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auditor import llm  # noqa: E402
from auditor.checks import run_checks  # noqa: E402
from auditor.evaluate import check_scenario, load, load_guide, score  # noqa: E402
from auditor.glossary import GlossaryIndex, extract  # noqa: E402
from auditor.review import review_catalog, review_string  # noqa: E402

TERMS = [
    {"id": "T1", "english": "invoice", "urdu": "انوائس", "evidence": "..."},
    {"id": "T2", "english": "workspace", "urdu": "ورک اسپیس", "evidence": "..."},
    {"id": "T3", "english": "sign in", "urdu": "سائن ان", "evidence": "..."},
]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise OSError("network is disabled in tests")

    monkeypatch.setattr(llm.urllib.request, "urlopen", blocked)


def kinds(source, target):
    return [f["type"] for f in run_checks({"k": source}, {"k": target})]


def answer(**overrides):
    base = {"back_translation": "x", "meaning_changed": False, "wrong_term_id": "none", "explanation": "x"}
    return lambda prompt, schema, max_tokens: {**base, **overrides}


@pytest.mark.parametrize("scenario", ["clean", "defects"])
def test_rules_match_seeded_truth(scenario):
    result = check_scenario(scenario)["verified_score"]
    assert result["missed"] == [] and result["false_alarms"] == []
    assert len(result["detected"]) == len(load(f"{scenario}/expected.json")["verified"])


@pytest.mark.parametrize("source,target,expected", [
    ("Hi {a} {b}", "{b} {a} سلام", []),
    ("Hi {{name}}", "سلام {name}", ["placeholder_mismatch"]),
    ("%1$s of %2$s", "%2$s از %1$s", []),
    ("%s and %s", "%s اور", ["placeholder_mismatch"]),
    ("Save 50% today", "آج 50% بچائیں", []),
    ("1,000 files", "1.000 فائلیں", []),
    ("1,000 files", "100 فائلیں", ["formatting_mismatch"]),
    ("Wait...", "انتظار کریں…", []),
    ("1,000 files.", "۱٬۰۰۰ فائلیں۔", []),
    ("1,000 files", "۱۰۰ فائلیں", ["formatting_mismatch"]),
    ("Ready?", "تیار ہیں؟", []),
    ("On {date}", "{تاریخ} کو", ["placeholder_mismatch"]),
    ("Name:", "Name", ["formatting_mismatch"]),
    ("<b>Hi</b>", "<b>سلام<b>", ["formatting_mismatch"]),
    ("a\nb", "a b", ["formatting_mismatch"]),
    ("Hi", " سلام", ["formatting_mismatch"]),
    ("Hi", None, ["empty_translation"]),
    ("Hi", "\t ", ["empty_translation"]),
])
def test_rule_edge_cases(source, target, expected):
    assert kinds(source, target) == expected


def test_missing_and_unexpected_keys():
    assert {f["type"] for f in run_checks({"a": "A"}, {"b": "B"})} == {"missing_key", "unexpected_key"}


def test_extraction_keeps_only_grounded_approved_terms():
    proposed = [("invoice", "انوائس", "approved"), ("invoice", "انوائس", "approved"),
                ("password", "پاس ورڈ", "approved"), ("widget", "وجیٹ", "undecided")]
    stub = lambda *a, **k: {"terms": [dict(zip(("english", "urdu", "status"), p)) for p in proposed]}
    accepted, rejected = extract(load_guide(), stub)
    assert [t["english"] for t in accepted] == ["invoice"]
    assert "انوائس" in accepted[0]["evidence"]
    assert len(rejected) == 3


def test_index_retrieval():
    index = GlossaryIndex(TERMS)
    assert index.search("Your invoices are ready")[0]["id"] == "T1"
    assert index.search("انوائس")[0]["id"] == "T1"
    assert {h["id"] for h in index.search("Sign in to open your workspace.")} == {"T2", "T3"}
    assert index.search("Hello") == []
    assert GlossaryIndex([]).search("invoice") == []


def test_retrieved_evidence_reaches_the_prompt():
    seen = {}

    def stub(prompt, schema, max_tokens):
        seen["prompt"], seen["ids"] = prompt, schema["properties"]["wrong_term_id"]["enum"]
        return answer(wrong_term_id="T1")(prompt, schema, max_tokens)

    found, _ = review_string("k", "Invoice ready", "رسید تیار ہے", GlossaryIndex(TERMS), stub)
    assert '"invoice" -> "انوائس"' in seen["prompt"] and seen["ids"] == ["none", "T1"]
    assert found[0]["type"] == "terminology" and found[0]["evidence"]["urdu"] == "انوائس"


def test_contradicted_terminology_claim_is_suppressed():
    found, dropped = review_string("k", "Invoice", "انوائسز", GlossaryIndex(TERMS), answer(wrong_term_id="T1"))
    assert found == [] and len(dropped) == 1


def test_review_does_not_modify_translations_and_skips_empty():
    source, target = {"a": "A", "b": "B", "c": "C"}, {"a": "X", "b": " "}
    before = json.dumps(target)
    result = review_catalog(source, target, GlossaryIndex(TERMS), answer(meaning_changed=True))
    assert json.dumps(target) == before
    assert result["reviewed"] == 1 and result["advisories"][0]["type"] == "meaning"


def test_model_failure_is_reported():
    def broken(*args, **kwargs):
        raise ValueError("bad json")

    result = review_catalog({"a": "A"}, {"a": "X"}, GlossaryIndex(TERMS), broken)
    assert result["errors"][0]["key"] == "a" and result["advisories"] == []


def test_score_counts():
    s = score([{"key": "a", "type": "x"}, {"key": "b", "type": "x"}], [["a", "x"], ["c", "x"]])
    assert (len(s["detected"]), len(s["missed"]), len(s["false_alarms"])) == (1, 1, 1)


def test_localhost_only():
    assert 'address = "127.0.0.1"' in (ROOT / ".streamlit/config.toml").read_text()
    assert llm.URL.startswith("http://127.0.0.1:")


@pytest.mark.parametrize("scenario", ["clean", "defects"])
def test_dashboard_renders_without_model(scenario):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio[0].set_value(scenario).run()
    assert not app.exception
    assert app.metric[1].value == str(len(load(f"{scenario}/expected.json")["verified"]))
