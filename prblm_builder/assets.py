"""The plugin version: cache-busts the plugin's static files and shows in its screens."""
import wagtail

from . import __version__


def version():
    return __version__


def version_label():
    """"prblm-builder 1.0.0 · Wagtail 8.1.1" — for the Layout tab and the Block library,
    so anyone reporting a problem can say what they're running."""
    return f"prblm-builder {__version__} · Wagtail {wagtail.__version__}"
