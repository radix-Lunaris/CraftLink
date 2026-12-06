"""Local browser UI for CraftLink.

The package contains only the presentation bridge and static assets. Networking
continues to live in mclink.core and the proven ClientController.
"""

from .app import WebClientApp, run_web
from .server import WebUIServer

__all__ = ["WebClientApp", "WebUIServer", "run_web"]
