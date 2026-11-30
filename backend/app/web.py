"""Serves the built app from the API, for a host that runs only one container (such as Render).

With docker compose, nginx serves the app instead and only /api reaches this server.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse


def serve_app(app: FastAPI, folder: Path) -> None:
    """Call after the API routes, so they are matched first. Does nothing if there is no build."""
    root = folder.resolve()
    index = root / "index.html"
    if not index.is_file():
        return

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def page(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)
        wanted = (root / path).resolve()
        if wanted.is_relative_to(root) and wanted.is_file() and wanted != index:
            return FileResponse(wanted)
        # Every other address is a page of the app.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
