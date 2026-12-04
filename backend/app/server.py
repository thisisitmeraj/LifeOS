"""Signal the Windows launcher only after Uvicorn owns its loopback listener."""

import os
from pathlib import Path

import uvicorn


class LocalServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            Path(os.environ.pop("LIFEOS_STARTUP_MARKER")).write_bytes(b"ready")


if __name__ == "__main__":
    config = uvicorn.Config(
        "app.main:app",
        host="127.0.0.1",
        port=int(os.environ["LIFEOS_BACKEND_PORT"]),
        access_log=False,
    )
    LocalServer(config).run()
