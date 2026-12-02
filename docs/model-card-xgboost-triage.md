# Model card: XGBoost metadata triage (Stage C')

Last reviewed: v8.2. Written from the code and the model file. Where the repository cannot answer a question, this card says so instead of guessing.

## What it does

A small gradient-boosted classifier looks at six numbers about a message and says "benign" or "suspicious" with a confidence. Its only job is to save an AI call: if it says **benign at 90% confidence or more** (`TRIAGE_SAFE_THRESHOLD`), the AI assessment step (Gemini) is skipped and the report is scored from the deterministic evidence alone. It never raises an alarm by itself and never lowers a score.

| # | Feature | How it is computed |
|---|---|---|
| 1 | `has_attachment` | any attachment present |
| 2 | `num_urls_in_body` | number of URLs extracted from the message |
| 3 | `sender_domain_age_days` | age of the **sender's own** domain; -1 when unknown |
| 4 | `auth_spf_pass` | SPF result is "pass" |
| 5 | `subject_length` | characters in the subject |
| 6 | `is_urgent_keyword_present` | any of 24 urgency words in subject or body |

## Safeguards around it

- Any suspicious attachment, and a short list of other heuristics in `pipeline.py`, **force** the AI review whatever the model says.
- The evidence floor (`evidence_floor.py`) applies after the skip: hard evidence (antivirus hits, a disguised program, a macro that launches PowerShell) still sets a minimum score.
- If the model file is missing or unreadable, triage reports "unavailable" and the AI step runs as normal (fail open).
- The model is loaded from `xgboost_phish_model.json` (XGBoost's own format, which cannot run code). The older pickle, which runs code when loaded, is only a fallback.

## What is not known (open)

- **What it was trained on.** The training data is not in the repository (`ai_engine/data/training_data.csv` is ignored) and the model file records nothing about its source. The training script **falls back to a synthetic dataset when no CSV is present**, and prints a warning when it does, so a model built that way is not trained on real email. The committed file's origin is being confirmed with the person who trained it; until then `xgboost_phish_model.provenance.json` says "unknown".
- **Whether the committed file came from the current script.** It did not, as the script stands: the file's stored settings are XGBoost's defaults (depth 6, learning rate 0.3), while the script sets depth 4 and learning rate 0.1.
- **How well it works.** No accuracy, false-positive rate or false-negative rate is claimed. The script prints a score on a random 20% of its own training data, which says nothing about other mail. Do not quote one.

## Known limits

- Six metadata features cannot see message content. A well-written phishing message from an established domain with a passing SPF result looks benign to it; that is why it can only skip the AI step, never decide a verdict.
- Domain age depends on a WHOIS lookup, which is unavailable offline and often incomplete; the model treats "unknown" as -1.
- SPF "pass" is read from the stored result and says nothing about DKIM or DMARC.
- The urgency keyword list is English only and includes common business words ("invoice", "payment", "bank").

## Retraining

```
cd backend/ai_engine
python train_triage_model.py        # needs data/training_data.csv with the six features and is_phishing (0/1)
```

The script writes the pickle, the JSON model and `xgboost_phish_model.provenance.json` (data source, row counts, a hash of the CSV, settings, library version). Commit the JSON and provenance file together, and keep the source of the CSV in the provenance record. A model trained without a CSV is a scaffold, and the record says `"synthetic": true`.

## Checks that run on every push

`tests/test_triage.py` checks feature extraction (including that another domain's age is never used for the sender), that the JSON model loads and gives the same answers as the pickle, the fallbacks, and that training writes a provenance record. `tests/test_regression_corpus.py` runs fixed phishing and benign messages through the whole pipeline.
