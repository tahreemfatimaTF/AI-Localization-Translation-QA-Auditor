"""Localhost dashboard. Run: streamlit run app.py"""
import html
import json

import streamlit as st

from auditor import llm
from auditor.evaluate import (RESULTS, SCENARIOS, build_glossary, check_scenario, load, load_guide,
                              review_scenario)
from auditor.glossary import GlossaryIndex

st.set_page_config(page_title="Translation QA Auditor", page_icon="🌐", layout="wide")

LABELS = {
    "missing_key": "Missing key", "empty_translation": "Empty translation",
    "placeholder_mismatch": "Broken placeholder", "formatting_mismatch": "Formatting",
    "unexpected_key": "Unexpected key", "terminology": "Terminology", "meaning": "Meaning",
}
saved = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else None
state = st.session_state
state.setdefault("glossary", saved["glossary"] if saved else None)
state.setdefault("reviews", {n: saved["scenarios"][n] for n in SCENARIOS} if saved else {})
state.setdefault("origin", {n: f"recorded run, {saved['run_at'][:10]}" for n in SCENARIOS} if saved else {})
state.setdefault("decisions", {})

with st.sidebar:
    st.header("Audit")
    scenario = st.radio("Scenario", list(SCENARIOS), format_func=SCENARIOS.get, index=1)
    online = llm.available()
    st.caption(f"Local model {llm.MODEL}: {'ready' if online else 'not available'}")
    if st.button("Run AI review", type="primary", disabled=not (online and state.glossary),
                 help="Reviews each translated string with the local model. Usually takes a minute or more."):
        bar = st.progress(0.0, "Starting")
        index = GlossaryIndex(state.glossary["terms"])
        state.reviews[scenario] = review_scenario(
            scenario, index, lambda n, total, key: bar.progress(n / total, f"{n} of {total}: {key}"))
        state.origin[scenario] = "live run, this session"
        state.decisions = {k: v for k, v in state.decisions.items() if k[0] != scenario}
        bar.empty()
    if st.button("Re-extract glossary", disabled=not online):
        with st.spinner("Reading the style guide"):
            try:
                state.glossary = build_glossary()
            except (OSError, ValueError, KeyError) as exc:
                st.error(f"Extraction failed: {exc}")
    st.divider()
    st.caption("Synthetic data only. The auditor never edits a translation file.")

st.title("Localization and Translation QA Auditor")
st.caption("English to Urdu. Rule-based defects are verified; AI findings are suggestions for a human linguist.")

checked = check_scenario(scenario)
reviewed = state.reviews.get(scenario)
source, target = load("source_en.json"), load(f"{scenario}/ur.json")

cols = st.columns(4)
cols[0].metric("Source strings", len(source))
cols[1].metric("Verified defects", len(checked["verified"]))
cols[2].metric("AI advisories", len(reviewed["advisories"]) if reviewed else "Not run")
cols[3].metric("AI review time", f"{reviewed['review_seconds']} s" if reviewed else "Not run")

tabs = st.tabs(["Verified defects", "AI advisories", "Glossary", "Measured results", "Translations"])

with tabs[0]:
    st.caption("Found by fixed rules, with no AI involved.")
    if checked["verified"]:
        st.dataframe(
            [{"Key": f["key"], "Defect": LABELS[f["type"]], "Detail": f["detail"],
              "English": f["source"], "Urdu": f["target"]} for f in checked["verified"]],
            hide_index=True, width="stretch",
            column_config={c: st.column_config.TextColumn(width="medium") for c in ("Detail", "English", "Urdu")})
    else:
        st.success("No rule-based defects in this file.")

with tabs[1]:
    st.warning("Not verified. The model can be wrong in both directions, so an Urdu speaker must decide.")
    if not reviewed:
        st.info("No AI review yet. Use Run AI review in the sidebar.")
    else:
        st.caption(f"Source: {state.origin[scenario]}. {reviewed['reviewed']} strings reviewed, "
                   f"{len(reviewed['suppressed'])} contradicted by the text and removed, "
                   f"{len(reviewed['errors'])} failed.")
        if not reviewed["advisories"]:
            st.info("The model raised no concerns. This does not prove the translations are correct.")
        for item in reviewed["advisories"]:
            with st.container(border=True):
                left, right = st.columns([4, 1])
                left.markdown(f"**{LABELS[item['type']]}** in `{item['key']}`")
                left.text(f"English: {item['source']}")
                left.html(f'<p dir="rtl" lang="ur" style="font-size:1.15rem;margin:0">{html.escape(item["target"])}</p>')
                left.text(f"Model's back translation: {item['back_translation']}\n"
                          f"Model's explanation: {item['explanation']}")
                if item["evidence"]:
                    e = item["evidence"]
                    left.info(f"Glossary evidence {e['id']}: {e['english']} → {e['urdu']}\n\n“{e['evidence']}”")
                slot = (scenario, item["key"], item["type"])
                options = ["Unreviewed", "Confirmed", "Dismissed"]
                state.decisions[slot] = right.selectbox(
                    "Human decision", options, index=options.index(state.decisions.get(slot, "Unreviewed")),
                    key="|".join(slot))
        if reviewed["errors"]:
            st.error("Some strings could not be reviewed.")
            st.dataframe(reviewed["errors"], hide_index=True)

with tabs[2]:
    if not state.glossary:
        st.info("No glossary yet. Use Re-extract glossary in the sidebar.")
    else:
        terms = state.glossary["terms"]
        query = st.text_input("Search the glossary", placeholder="Try: invoices, or انوائس")
        rows = GlossaryIndex(terms).search(query, limit=10) if query.strip() else terms
        if rows:
            st.dataframe(
                [{"ID": t["id"], "English": t["english"], "Approved Urdu": t["urdu"],
                  **({"Match": t["score"]} if "score" in t else {}), "Evidence in style guide": t["evidence"]}
                 for t in rows], hide_index=True, width="stretch")
        else:
            st.info("No matching term.")
        if state.glossary["rejected"]:
            st.caption("Proposed by the model but not accepted")
            st.dataframe(state.glossary["rejected"], hide_index=True, width="stretch")
        with st.expander("Synthetic style guide"):
            st.text(load_guide())

with tabs[3]:
    st.caption("Compared with the seeded ground truth. The samples are tiny, so these counts are not accuracy estimates.")
    rows = []
    for name, label in SCENARIOS.items():
        row = check_scenario(name)
        pairs = [("Rules", row["verified_score"], f"{row['check_ms']} ms")]
        if name in state.reviews:
            r = state.reviews[name]
            pairs.append(("AI review", r["advisory_score"], f"{r['review_seconds']} s"))
        for method, s, took in pairs:
            rows.append({"Scenario": label, "Method": method, "Seeded": s["seeded"], "Detected": len(s["detected"]),
                         "Missed": len(s["missed"]), "False alarms": len(s["false_alarms"]), "Time": took,
                         "Missed items": ", ".join(f"{k} ({t})" for k, t in s["missed"]),
                         "False alarm items": ", ".join(f"{k} ({t})" for k, t in s["false_alarms"])})
    st.dataframe(rows, hide_index=True, width="stretch")
    if state.glossary:
        s = state.glossary["score"]
        st.markdown(f"**Glossary extraction:** {len(s['correct'])} of {s['expected']} approved terms correct, "
                    f"{len(s['missed'])} missed, {len(s['wrong'])} wrong, in {state.glossary['seconds']} s.")

with tabs[4]:
    st.dataframe([{"Key": k, "English": v, "Urdu": target.get(k)} for k, v in source.items()],
                 hide_index=True, width="stretch")

report = {
    "scenario": scenario, "verified_defects": checked["verified"],
    "ai_advisories": [{**a, "human_decision": state.decisions.get((scenario, a["key"], a["type"]), "Unreviewed")}
                      for a in reviewed["advisories"]] if reviewed else None,
}
st.sidebar.download_button("Download report (JSON)", json.dumps(report, indent=2, ensure_ascii=False),
                           f"audit_{scenario}.json", "application/json")
