"""Shared fixtures for the Python test suite."""

import pytest


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    """Give each test its own HOME.

    The orchestrator caches successful answers in
    ~/.pyinferencemanager/cache.db. Without this, tests would write to the
    developer's real cache and a rerun could be answered from it.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
