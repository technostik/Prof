"""Student pad plugin entrypoints."""

from modules.trainer.plugin_base import load_plugin_ui
from modules.trainer.plugins.student_pad.core import StudentPadPluginCore

plugin_core = StudentPadPluginCore
plugin_ui = load_plugin_ui("modules.trainer.plugins.student_pad.ui", "StudentPadPluginUI")
plugin = StudentPadPluginCore
