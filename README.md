# AI Localization and Translation QA Auditor

[![Offline tests](https://github.com/tahreemfatimaTF/AI-Localization-Translation-QA-Auditor/actions/workflows/tests.yml/badge.svg)](https://github.com/tahreemfatimaTF/AI-Localization-Translation-QA-Auditor/actions/workflows/tests.yml)

Audits English to Urdu software translation files. Fixed rules report **verified defects**. A local
model (Ollama `gemma3:4b`) adds **advisory findings** about terminology and meaning, with glossary
evidence, for a human to confirm or dismiss. The tool never edits a translation.

All data is synthetic. **No linguistic accuracy is claimed:** the Urdu samples and the AI findings
have not been validated by a professional linguist.

## How it works

1. **Glossary extraction.** The model reads an informal style guide and proposes English/Urdu pairs.
   A pair is accepted only if the model marks it approved, the scripts are right, and both terms occur
   together in the guide. The quoted passage is kept as evidence.
2. **Retrieval.** Accepted terms go into a searchable in-memory TF-IDF index (words and character
   trigrams, not neural embeddings). For each string, the relevant terms are added to the review prompt.
3. **Rules, no AI.** Missing or unexpected keys, empty translations, changed placeholders, and
   formatting: markup tags, numbers, end punctuation, line breaks, outer whitespace. Urdu digits
   and punctuation are treated as equal to their Latin counterparts.
4. **AI review.** The model back-translates each string, then flags changed meaning or an unapproved
   term. A terminology claim is removed if the approved term is actually in the translation.

## Run it

Needs Python 3.12+ and, for live AI features, [Ollama](https://ollama.com).

```
pip install -r requirements.txt
ollama pull gemma3:4b
streamlit run app.py
```

The dashboard listens only on http://127.0.0.1:8561. Without Ollama it shows the recorded run.
See [DEMO.md](DEMO.md) for a walkthrough.

```
python -m pytest -v                    # offline tests, model stubbed
python -m auditor.evaluate             # live evaluation, rewrites evals/results.json
python -m auditor.evaluate --offline   # rules only
python tools/security_scan.py          # secrets, emails and local paths in files and full history
```

## Measured results

One recorded run ([evals/results.json](evals/results.json)) with `gemma3:4b` on CPU. The clean scenario
has 12 strings; the other has 12 seeded defects across a 12-string file (7 for rules, 5 for AI).
A finding counts as detected only if both the key and the defect type match.

**Rules (deterministic)**

| Scenario | Seeded | Detected | Missed | False alarms | Time |
|---|---|---|---|---|---|
| Clean | 0 | 0 | 0 | 0 | 0.7 ms |
| Seeded defects | 7 | 7 | 0 | 0 | 0.2 ms |

**AI review (advisory)**

| Scenario | Seeded | Detected | Missed | False alarms | Time |
|---|---|---|---|---|---|
| Clean | 0 | 0 | 0 | 3 | 110.9 s |
| Seeded defects | 5 | 3 | 2 | 3 | 94.2 s |

**Glossary extraction:** 5 of 7 approved terms correct, 2 missed, 2 wrong, in 36.5 s.

What the numbers mean:

- The rules and the seeded defects were written together, so 7 of 7 is a regression check, not an
  estimate of performance on real files.
- The AI review is weak. It gave as many false alarms as detections on the defect file and also flagged
  3 of 12 clean strings. It flagged `project.delete` in both files, so that detection shows little real
  discrimination.
- `auth.sign_in` was missed because extraction never accepted "workspace" (the model wrote "work space"),
  so there was no evidence to retrieve. `backup.done` was missed even though its term was in the glossary.
- One AI "false alarm", `quota.limit`, is on a string whose number really is wrong. The rules own that defect.
- The check for terms already present removed 4 wrong terminology claims on the clean file and 2 on the other.
- The extraction and review prompts were each revised once during development, and there is no separate
  held-out set.

## Limitations

- Plural and select messages in ICU syntax are not parsed.
- Number checks compare digits only, so `1.5` and `15` look the same.
- The security scan matches known patterns; it is not a guarantee that no secret exists.
- A quiet AI review does not mean a translation is correct.
