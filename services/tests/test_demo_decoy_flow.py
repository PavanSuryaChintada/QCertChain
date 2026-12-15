"""The judges' demo (no-Docker path) runs end to end: deception evidence alone stays a candidate, with a strong page
signal it confirms, and the sealed bundle verifies (main() returns 0 only then)."""
import sys

from scripts import demo_decoy_flow


def test_no_docker_demo_runs_and_only_confirms_with_a_page_signal(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo_decoy_flow.tempfile, "mkdtemp", lambda **_: str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["demo_decoy_flow", "--no-docker"])
    assert demo_decoy_flow.main() == 0
    out = capsys.readouterr().out
    assert "no strong signal: candidate" in out and "phishing-kit page:         confirmed" in out
