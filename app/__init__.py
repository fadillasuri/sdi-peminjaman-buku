
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from . import db
from .routes import bp


SERVICE = "perpustakaan-app"
access_log = logging.getLogger("access")


def _setup_logger():
    if not access_log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        access_log.addHandler(handler)
        access_log.setLevel(logging.INFO)
        access_log.propagate = False


def create_app(config=None):
    app = Flask(__name__)

    app.config.update(
        # Secret key untuk session dan flash notification
        SECRET_KEY=os.getenv(
            "SECRET_KEY",
            "perpuskampus-dev-secret-key-change-in-production"
        ),

        APP_ENV=os.getenv("APP_ENV", "dev"),
        APP_VERSION=os.getenv("APP_VERSION", "1.0.0"),
        GIT_COMMIT=os.getenv("GIT_COMMIT", "unknown"),
        DB_PATH=os.getenv("DB_PATH", "data/app.db"),
        STARTED_AT=datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ),
    )

    if config:
        app.config.update(config)

    _setup_logger()

    db.init_app(app)

    with app.app_context():
        db.init_db()

    app.register_blueprint(bp)

    @app.before_request
    def start():
        g.request_id = (
            request.headers.get("X-Request-ID")
            or uuid.uuid4().hex[:12]
        )
        g.t0 = time.perf_counter()

    @app.after_request
    def finish(resp):
        duration_ms = round(
            (time.perf_counter() - g.t0) * 1000,
            2
        )

        resp.headers["X-Request-ID"] = g.request_id

        route = (
            request.url_rule.rule
            if request.url_rule
            else request.path
        )

        access_log.info(json.dumps({
            "time": datetime.now(timezone.utc).isoformat(
                timespec="milliseconds"
            ),
            "service": SERVICE,
            "env": app.config["APP_ENV"],
            "version": app.config["APP_VERSION"],
            "request_id": g.request_id,
            "method": request.method,
            "route": route,
            "status": resp.status_code,
            "duration_ms": duration_ms,
        }))

        return resp

    @app.errorhandler(HTTPException)
    def http_error(exc):
        rid = getattr(g, "request_id", "-")

        return jsonify(
            error=exc.name.lower().replace(" ", "_"),
            message=exc.description,
            request_id=rid
        ), exc.code

    return app
