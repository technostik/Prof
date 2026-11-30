"""Suggest plugin entrypoints."""

from modules.trainer.plugin_base import load_plugin_ui
from modules.trainer.plugins.suggest.core import SuggestPluginCore

plugin_core = SuggestPluginCore
plugin_ui = load_plugin_ui("modules.trainer.plugins.suggest.ui", "SuggestPluginUI")
plugin = SuggestPluginCore
