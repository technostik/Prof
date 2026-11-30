"""
Regression tests for the headless (no Streamlit) runtime.

The production API image ships without Streamlit.  Two invariants must hold:

- Trainer plugins still load their cores when Streamlit is absent (UI optional).
- The rag_bench LLM monitor callback never raises for a missing Streamlit,
  because it is registered on every LLM call at API startup.
"""

import sys
from importlib.abc import MetaPathFinder

import pytest

import modules.rag_bench.rag_bench_core as rag_bench_core
from modules.trainer.plugin_base import PluginManager

TRAINER_PLUGIN_IDS = {"student_pad", "memory", "pedagogical_memory", "suggest"}


class _BlockStreamlit(MetaPathFinder):
    """Meta path finder that makes ``import streamlit`` fail."""

    def find_spec(self, fullname, path=None, target=None):
        if fullname == "streamlit" or fullname.startswith("streamlit."):
            raise ModuleNotFoundError("No module named 'streamlit'")
        return None


@pytest.fixture()
def no_streamlit(monkeypatch):
    monkeypatch.setitem(sys.modules, "streamlit", None)
    monkeypatch.setitem(sys.modules, "streamlit.components", None)
    monkeypatch.setattr(sys, "meta_path", [_BlockStreamlit(), *sys.meta_path])
    yield


def test_plugins_load_cores_without_streamlit(no_streamlit):
    plugin_manager = PluginManager()

    assert set(plugin_manager.plugins) == TRAINER_PLUGIN_IDS
    assert plugin_manager.ui_plugins == {}


def test_rag_bench_capture_survives_missing_streamlit(no_streamlit, monkeypatch):
    """Without the guard the post-Streamlit tail (trimming) never runs."""
    monkeypatch.setattr(rag_bench_core, "_captured_interactions", [])
    monkeypatch.setattr(rag_bench_core, "_max_stored", 1)

    # The interaction is appended *before* the Streamlit block, so length alone
    # cannot detect the regression: _max_stored=1 makes the trimming that runs
    # *after* it observable.
    monitor_data = {"messages": [], "response": "hello", "llm_id": "test-llm"}

    rag_bench_core.capture_llm_response(monitor_data)
    rag_bench_core.capture_llm_response(monitor_data)

    assert len(rag_bench_core._captured_interactions) == 1