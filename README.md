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

The live evaluation is being recorded and will be added in the next commit.

## Limitations

- Plural and select messages in ICU syntax are not parsed.
- Number checks compare digits only, so `1.5` and `15` look the same.
- The security scan matches known patterns; it is not a guarantee that no secret exists.
- A quiet AI review does not mean a translation is correct.
