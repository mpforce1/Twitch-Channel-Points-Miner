# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import logging
from pathlib import Path
from threading import Thread

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.serving import make_server

from TwitchChannelPointsMiner.dashboard.state import (
    DashboardEventHandler,
    DashboardState,
)

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(state: DashboardState) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config["JSON_AS_ASCII"] = False

    @app.get("/")
    def index():
        return send_from_directory(str(STATIC_DIR), "index.html")

    @app.get("/api/state")
    def api_state():
        return jsonify(state.snapshot())

    @app.get("/api/logs")
    def api_logs():
        tail = request.args.get("tail", default=200, type=int)
        level = request.args.get("level", default="ALL", type=str)
        query = request.args.get("q", default="", type=str)
        return jsonify(state.read_logs(tail=tail, level=level, query=query))

    @app.get("/api/stream")
    def api_stream():
        def event_stream():
            last_version = -1
            try:
                while True:
                    new_version = state.wait_for_update(last_version, timeout=3.0)
                    last_version = new_version
                    payload = json.dumps(state.snapshot(), ensure_ascii=False)
                    yield f"data: {payload}\n\n"
            except GeneratorExit:
                return

        return Response(
            event_stream(),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    return app


class DashboardServer(Thread):
    """Daemon thread serving the Material 3 Expressive web dashboard."""

    def __init__(
        self,
        state: DashboardState,
        host: str = "127.0.0.1",
        port: int = 5025,
    ):
        super().__init__(daemon=True, name="DashboardServer")
        self.state = state
        self.host = host
        self.port = int(port)
        self.app = create_app(state)
        self._server = make_server(self.host, self.port, self.app, threaded=True)

    def run(self) -> None:
        logger.info(
            f"Dashboard running on http://{self.host}:{self.port}/",
            extra={"emoji": ":globe_with_meridians:"},
        )
        self._server.serve_forever()

    def shutdown(self) -> None:
        try:
            self._server.shutdown()
        except Exception:
            pass


def create_dashboard(
    username: str = "",
    data_dir: Path | None = None,
    logs_dir: Path | None = None,
) -> tuple[DashboardState, DashboardEventHandler]:
    state = DashboardState(username=username, data_dir=data_dir, logs_dir=logs_dir)
    handler = DashboardEventHandler(state)
    return state, handler
