"""The hand-made regression cases: fixed phishing and benign messages must stay on the right side of the line.

This is a tripwire for changes to detection logic, not a measurement of detection quality
(see eval/regression/README.md). Runs offline: no AI model, no live threat intelligence.
"""
import json
import os

import pytest

import pipeline
from db.connection import set_db
from db.fake_mongo import FakeDatabase

ROOT = os.path.join(os.path.dirname(__file__), "..", "eval", "regression")
MANIFEST = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
ORDER = {band: i for i, band in enumerate(MANIFEST["bands"])}
KNOWN_GAPS = MANIFEST.get("known_gaps", {})


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("THREAT_INTEL_LIVE", "0")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)


def analyse(name):
    set_db(FakeDatabase())                      # a fresh database each time: no campaign carry-over between cases
    with open(os.path.join(ROOT, "cases", name + ".eml"), "rb") as f:
        return pipeline.analyze_email_upload(name + ".eml", f.read(), None, None, {"requested": False, "token": None})


def test_every_case_file_has_an_expectation_and_the_reverse():
    files = {f[:-4] for f in os.listdir(os.path.join(ROOT, "cases")) if f.endswith(".eml")}
    assert files == set(MANIFEST["cases"]), "add or remove the manifest entry together with the .eml file"


def test_both_kinds_are_represented():
    labels = [c["label"] for c in MANIFEST["cases"].values()]
    assert labels.count("phishing") >= 5 and labels.count("benign") >= 5


@pytest.mark.parametrize("name", sorted(MANIFEST["cases"]))
def test_case_stays_on_the_right_side(name):
    spec = MANIFEST["cases"][name]
    report = analyse(name)
    band = report["verdict_band"]
    if name in KNOWN_GAPS:
        pytest.xfail(KNOWN_GAPS[name])
    if "min_band" in spec:
        assert ORDER[band] >= ORDER[spec["min_band"]], f"{name}: {spec['why']} -> got {band} (score {report['risk_score']}), wanted at least {spec['min_band']}"
    if "max_band" in spec:
        assert ORDER[band] <= ORDER[spec["max_band"]], f"{name}: {spec['why']} -> got {band} (score {report['risk_score']}), wanted at most {spec['max_band']}"


def test_no_benign_case_is_flagged_and_no_phishing_case_is_called_safe():
    wrong = []
    for name, spec in MANIFEST["cases"].items():
        band = analyse(name)["verdict_band"]
        if spec["label"] == "benign" and band == "danger":
            wrong.append(f"{name} flagged as danger")
        if spec["label"] == "phishing" and band == "safe":
            wrong.append(f"{name} called safe")
    assert wrong == []


def test_hard_evidence_holds_a_case_up_even_when_the_ai_obeys_the_email(monkeypatch):
    import copy
    real = pipeline.analyze_with_stage_g

    def obey(context):
        out = copy.deepcopy(real(context))
        out["final_assessment"].update(risk_score=0, verdict="LIKELY LEGITIMATE")
        return out
    monkeypatch.setattr(pipeline, "analyze_with_stage_g", obey)
    # The script and the disguised program carry hard evidence, so the floor holds them up even if the AI obeys.
    assert analyse("phish_disguised_program")["verdict_band"] == "danger"
