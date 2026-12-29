import base64
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

MAIN = Path(__file__).resolve().parent.parent / "gcp" / "budget_killswitch" / "main.py"


@pytest.fixture
def killswitch(monkeypatch):
    # Stub the cloud-only dependencies so the pure decision logic is testable offline.
    ff = ModuleType("functions_framework")
    ff.cloud_event = lambda fn: fn
    gac = ModuleType("googleapiclient")
    gac.discovery = ModuleType("googleapiclient.discovery")
    monkeypatch.setitem(sys.modules, "functions_framework", ff)
    monkeypatch.setitem(sys.modules, "googleapiclient", gac)
    monkeypatch.setitem(sys.modules, "googleapiclient.discovery", gac.discovery)
    monkeypatch.setenv("PROJECT_ID", "test-project")

    spec = importlib.util.spec_from_file_location("budget_killswitch", MAIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("cost", "budget", "expected"),
    [(0.10, 1.0, False), (0.99, 1.0, False), (1.0, 1.0, True), (3.5, 1.0, True), (5.0, 0, False)],
)
def test_should_disable(killswitch, cost, budget, expected):
    assert killswitch.should_disable({"costAmount": cost, "budgetAmount": budget}) is expected


def _run(killswitch, monkeypatch, cost, billing_enabled=True, dry_run=False):
    """Sends one budget notification; returns the billing changes it made."""
    changes = []

    class Call:
        def __init__(self, result):
            self.execute = lambda: result

    class Projects:
        def getBillingInfo(self, name):
            return Call({"billingEnabled": billing_enabled})

        def updateBillingInfo(self, name, body):
            changes.append((name, body))
            return Call({})

        def testIamPermissions(self, resource, body):
            return Call(body)

    service = type("Service", (), {"projects": lambda self: Projects()})()
    monkeypatch.setattr(killswitch.discovery, "build", lambda *a, **k: service, raising=False)
    monkeypatch.setattr(killswitch, "DRY_RUN", dry_run)
    data = base64.b64encode(json.dumps({"costAmount": cost, "budgetAmount": 1}).encode())
    killswitch.stop_billing(type("Event", (), {"data": {"message": {"data": data}}})())
    return changes


def test_unlinks_billing_only_when_the_budget_is_reached(killswitch, monkeypatch):
    assert _run(killswitch, monkeypatch, 0.5) == []
    assert _run(killswitch, monkeypatch, 1.0) == [("projects/test-project", {"billingAccountName": ""})]
    assert _run(killswitch, monkeypatch, 2.0, billing_enabled=False) == []
    assert _run(killswitch, monkeypatch, 2.0, dry_run=True) == []
