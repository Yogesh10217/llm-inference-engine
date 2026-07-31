import os
import json
import pytest
from deploy.scripts.chaos.chaos_test import run_chaos_scenarios
from deploy.scripts.dr.validate_dr import validate_disaster_recovery
from deploy.scripts.benchmarks.benchmark import run_benchmarks
from deploy.scripts.reliability.soak_test import run_soak_test_summary

def test_chaos_scenarios():
    assert run_chaos_scenarios() is True

def test_disaster_recovery_validation():
    assert validate_disaster_recovery() is True

def test_benchmark_execution():
    res = run_benchmarks()
    assert "benchmarks" in res
    assert len(res["benchmarks"]) == 4
    assert res["benchmarks"][0]["target_rps"] == 100

def test_soak_test_summary():
    assert run_soak_test_summary() is True

def test_grafana_dashboard_json_validity():
    dashboard_path = os.path.join("deploy", "grafana", "dashboards", "production_overview.json")
    assert os.path.exists(dashboard_path)
    with open(dashboard_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["title"] == "LLM Inference Engine - Production Operations Dashboard"
    assert len(data["panels"]) >= 7
