"""Camly: camera intelligence in one API call.

    from camly import Camly

    camly = Camly()                      # reads CAMLY_API_KEY
    run = camly.check("exit.jpg", "Is the marked fire exit blocked?")
    print(run["result"]["flagged"])

Docs: https://platform.camly.ai/docs
"""

from .client import Camly, CamlyError
from .webhooks import verify_webhook

__all__ = ["Camly", "CamlyError", "verify_webhook"]
__version__ = "0.1.0"
