"""Pedagogical memory plugin entrypoints."""

from modules.trainer.plugin_base import load_plugin_ui
from modules.trainer.plugins.pedagogical_memory.core import PedagogicalMemoryPluginCore

plugin_core = PedagogicalMemoryPluginCore
plugin_ui = load_plugin_ui(
    "modules.trainer.plugins.pedagogical_memory.ui", "PedagogicalMemoryPluginUI"
)
plugin = PedagogicalMemoryPluginCore
