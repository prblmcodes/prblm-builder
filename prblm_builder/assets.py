"""The plugin version, used to cache-bust the plugin's static files."""
from . import __version__


def version():
    return __version__
