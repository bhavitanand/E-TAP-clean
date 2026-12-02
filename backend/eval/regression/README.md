# Regression cases

Fourteen hand-made emails (`cases/*.eml`, written by `build_cases.py`) with the band each must stay on (`manifest.json`). `tests/test_regression_corpus.py` runs them offline on every push.

**What this is:** a tripwire. If a change to detection logic moves a phishing message to "safe" or a normal message to "danger", CI fails and the case name says which and why.

**What this is not:** a measurement. Fourteen invented messages say nothing about real-world detection rates, and none should be quoted from them. For rates, run `python -m eval.run_eval` on a real labelled corpus and read its confidence intervals.

**Adding a case:** add the message in `build_cases.py`, run it, then add its manifest entry with the band it *should* have based on what the message is, not on what the system printed. If the system gets it wrong, list it under `known_gaps` with the reason; it is then reported as an expected failure instead of hidden.
