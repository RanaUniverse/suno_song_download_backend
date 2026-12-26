"""
web_server.py

This is for running the web server for this app
"""

import os

import uvicorn

from app.config import get_settings
from app.features.suno_mobile_server import (
    app,  # type: ignore This need for import here
)
from app.features.suno_mobile_server import (
    get_local_ip,
)

#

settings = get_settings()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", settings.app.port))
    print(f"📱 Open on phone: http://{get_local_ip()}:{port}")
    uvicorn.run(
        "web_server:app",
        host="0.0.0.0",
        port=port,
        access_log=False,
    )
