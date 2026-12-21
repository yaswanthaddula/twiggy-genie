import json
import pytest
from app.config import get_settings
from app.evaluation.run_evaluation import run_evaluation


def test_live_evaluation_refuses_without_gemini_key(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        run_evaluation(mode="live", output_dir=tmp_path)


def test_evaluation_runner_reports_malformed_intents(tmp_path):
    bad_intents = tmp_path / "bad_intents.json"
    bad_intents.write_text(
        json.dumps([{"id": 999, "profile": {}, "text": ""}]),
        encoding="utf-8",
    )
    report = run_evaluation(
        mode="deterministic",
        intents_path=bad_intents,
        output_dir=tmp_path / "reports",
    )
    assert report["mode"] == "deterministic_test"
    assert report["metrics"]["total_intents"] == 1
    assert report["metrics"]["failed_intents"] == 1
    assert report["failures"][0]["failure_category"] == "malformed_intent"
