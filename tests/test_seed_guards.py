import sys

import pytest

from backend.scripts import seed_test_accounts


def invoke_seed(monkeypatch):
    monkeypatch.setattr(sys, "argv", [
        "seed_test_accounts",
        "--database", "data/vibly-test-guard.sqlite3",
        "--uploads", "data/test_uploads/vibly-test-guard",
        "--confirm-isolated-test-db",
    ])


def test_seed_requires_explicit_nonproduction_environment(monkeypatch):
    invoke_seed(monkeypatch)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    with pytest.raises(SystemExit, match="APP_ENV must be development or test"):
        seed_test_accounts.main()


def test_seed_refuses_production_even_with_local_search_enabled(monkeypatch):
    invoke_seed(monkeypatch)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    with pytest.raises(SystemExit, match="APP_ENV must be development or test"):
        seed_test_accounts.main()
