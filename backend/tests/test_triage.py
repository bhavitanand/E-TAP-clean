"""
Unit tests for Feature 1: Stage C' XGBoost Metadata Triage
"""

import sys
import os
import unittest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai_engine.triage_model import extract_features, predict_triage, FEATURE_NAMES


class TestTriageModel(unittest.TestCase):

    def test_extract_features_normal(self):
        email = {"subject": "Normal weekly status update", "body_text": "Here is the summary.", "from_email": "alice@company.com"}
        header_analysis = {"spf": {"result": "pass"}}
        attachment_analysis = {"attachments": []}
        iocs = {"urls": ["https://company.com/portal"]}
        threat_intel = {"domain_info": {"company.com": {"age_days": 1500}}}

        feats = extract_features(email, header_analysis, attachment_analysis, iocs, threat_intel)
        self.assertEqual(feats.shape, (1, 6))
        # has_attachment: 0, num_urls: 1, domain_age: 1500, spf_pass: 1, subject_len > 0, urgent: 0
        self.assertEqual(feats[0][0], 0.0)
        self.assertEqual(feats[0][1], 1.0)
        self.assertEqual(feats[0][2], 1500.0)
        self.assertEqual(feats[0][3], 1.0)
        self.assertEqual(feats[0][5], 0.0)

    def test_extract_features_defensive_edge_cases(self):
        # Empty/None dictionaries must never crash and domain age must default safely to -1
        feats = extract_features(None, None, None, None, None)
        self.assertEqual(feats.shape, (1, 6))
        self.assertEqual(feats[0][0], 0.0)  # has_attachment
        self.assertEqual(feats[0][1], 0.0)  # num_urls
        self.assertEqual(feats[0][2], -1.0) # sender_domain_age_days default -1
        self.assertEqual(feats[0][3], 0.0)  # auth_spf_pass
        self.assertEqual(feats[0][4], 0.0)  # subject_length
        self.assertEqual(feats[0][5], 0.0)  # is_urgent_keyword_present

    def test_extract_features_urgent_keyword(self):
        email = {"subject": "URGENT: Your account has been suspended", "body_text": "Please login immediately to verify."}
        feats = extract_features(email, {}, {}, {})
        self.assertEqual(feats[0][5], 1.0)  # urgent detected

    def test_predict_triage_runs(self):
        feats = np.array([[0.0, 0.0, 3000.0, 1.0, 30.0, 0.0]], dtype=np.float32)
        res = predict_triage(feats)
        self.assertIn("available", res)
        if res["available"]:
            self.assertIn("label", res)
            self.assertIn("confidence", res)
            self.assertIn("is_safe", res)
            self.assertIn(res["label"], [0, 1])
            self.assertGreaterEqual(res["confidence"], 0.0)
            self.assertLessEqual(res["confidence"], 1.0)


if __name__ == "__main__":
    unittest.main()


# ---------- v8.2: the sender's own domain age, and how the model is loaded ----------

def _features(domain_info, from_email="x@sender-unknown.example"):
    from ai_engine.triage_model import extract_features
    return extract_features({"from_email": from_email, "subject": "hi"}, {}, {}, {}, {"domain_info": domain_info})[0]


def test_the_sender_domains_age_is_used_when_known():
    assert _features({"sender-unknown.example": {"age_days": 400}, "other.example": {"age_days": 9000}})[2] == 400.0


def test_another_domains_age_is_never_used_for_the_sender():
    """A link target's age must not stand in for an unresolvable sender: old domains in the body would make it look established."""
    assert _features({"old-famous-site.example": {"age_days": 9000}})[2] == -1.0


def test_unknown_or_nonsense_age_is_minus_one():
    for bad in (None, float("nan"), -5, "old"):
        assert _features({"sender-unknown.example": {"age_days": bad}})[2] == -1.0
    assert _features({})[2] == -1.0


def test_the_json_model_is_what_loads_and_it_matches_the_pickle(monkeypatch):
    import warnings
    import joblib
    import numpy as np
    from ai_engine import triage_model as tm
    monkeypatch.setattr(tm, "_TRIAGE_MODEL_LOADED", False)
    loaded = tm._get_model()
    assert type(loaded).__name__ == "XGBClassifier"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        old = joblib.load(tm._MODEL_PATH)
    rng = np.random.default_rng(1)
    X = np.column_stack([rng.integers(0, 2, 300), rng.integers(0, 10, 300), rng.choice([-1, 30, 900, 5000], 300),
                         rng.integers(0, 2, 300), rng.integers(3, 100, 300), rng.integers(0, 2, 300)]).astype(float)
    assert np.allclose(loaded.predict_proba(X), old.predict_proba(X))


def test_an_unreadable_json_model_falls_back_to_the_pickle(monkeypatch, tmp_path):
    from ai_engine import triage_model as tm
    bad = tmp_path / "broken.json"
    bad.write_text("{not a model")
    monkeypatch.setattr(tm, "_MODEL_JSON_PATH", str(bad))
    monkeypatch.setattr(tm, "_TRIAGE_MODEL_LOADED", False)
    assert tm._get_model() is not None


def test_with_no_model_files_triage_is_unavailable_and_never_calls_anything_safe(monkeypatch, tmp_path):
    import numpy as np
    from ai_engine import triage_model as tm
    monkeypatch.setattr(tm, "_MODEL_JSON_PATH", str(tmp_path / "none.json"))
    monkeypatch.setattr(tm, "_MODEL_PATH", str(tmp_path / "none.pkl"))
    monkeypatch.setattr(tm, "_TRIAGE_MODEL_LOADED", False)
    result = tm.predict_triage(np.zeros((1, 6)))
    assert result["available"] is False and result["is_safe"] is False


def test_the_provenance_record_does_not_claim_more_than_is_known():
    import json, os
    from ai_engine import triage_model as tm
    record = json.load(open(os.path.join(tm._MODELS_DIR, "xgboost_phish_model.provenance.json"), encoding="utf-8"))
    assert record["features"] == tm.FEATURE_NAMES
    if record.get("training_csv_sha256") is None:
        assert "unknown" in record["data_source"] and "not recorded" in record["status"]


def test_training_writes_a_provenance_record(monkeypatch, tmp_path):
    import json
    from ai_engine import train_triage_model as tr
    small = tr.generate_synthetic_baseline          # the real generator, asked for a small set so the test is quick
    monkeypatch.setattr(tr, "generate_synthetic_baseline", lambda n_samples=1200: small(200))
    for name, filename in (("MODEL_OUT_PATH", "m.pkl"), ("MODEL_JSON_PATH", "m.json"),
                           ("PROVENANCE_PATH", "m.provenance.json"), ("CSV_DATA_PATH", "data.csv")):
        monkeypatch.setattr(tr, name, str(tmp_path / filename))
    monkeypatch.setattr(tr, "MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(tr.os, "makedirs", lambda *a, **k: None)
    tr.train()
    record = json.load(open(tmp_path / "m.provenance.json", encoding="utf-8"))
    assert record["synthetic"] is True and "not real email" in record["data_source"]
    assert record["rows"] == 200 and record["class_counts"] == {"benign": 100, "phishing": 100}
    assert record["features"] == tr.FEATURE_NAMES and len(record["training_csv_sha256"]) == 64
    assert (tmp_path / "m.json").exists() and (tmp_path / "m.pkl").exists()
