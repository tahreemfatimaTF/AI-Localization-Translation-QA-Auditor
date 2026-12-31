# Demo (about 3 minutes)

1. Run `streamlit run app.py` and open http://127.0.0.1:8561.
2. **Seeded defects** is selected. The *Verified defects* tab lists what the fixed rules found.
3. Open *AI advisories*. Each item shows the model's back translation and any glossary evidence.
   Set a human decision on one item.
4. Open *Glossary*. Search for `invoices`, then for `انوائس`. Each term quotes the style guide.
5. Open *Measured results* for detected, missed and false alarm counts. Rules and AI are on separate rows.
6. Switch to **Clean translations**. The rules should be silent. Any AI advisory here is a false alarm.
7. Optional: press **Run AI review** for a live run (needs Ollama), then download the JSON report.
