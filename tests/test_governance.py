"""Governance files: the RACI has exactly one Accountable per task."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_raci", ROOT / "governance" / "check_raci.py")
check_raci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_raci)


def test_repo_raci_is_valid():
    assert check_raci.check() == []


def test_raci_check_catches_zero_or_two_accountables(tmp_path):
    bad = tmp_path / "raci.csv"
    bad.write_text("task,owner,steward\nNobody accountable,R,C\nTwo accountables,A,A/R\n", encoding="utf-8")
    errors = check_raci.check(bad)
    assert len(errors) == 2
