"""Memory plugin entrypoints."""

from modules.trainer.plugin_base import load_plugin_ui
from modules.trainer.plugins.memory.core import MemoryPluginCore

plugin_core = MemoryPluginCore
plugin_ui = load_plugin_ui("modules.trainer.plugins.memory.ui", "MemoryPluginUI")
plugin = MemoryPluginCore
