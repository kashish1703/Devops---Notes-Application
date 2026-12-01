import json
import logging
import time
from datetime import datetime, timezone
from flask import Flask, g, jsonify, render_template, request
from app.auth import load_current_user
from app.config import Config
from app.db import close_db, init_db


class JsonLogFormatter(logging.Formatter):
    """Emit structured JSON logs compatible with Fluentd and ELK Stack."""

    def format(self, record):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_fields"):
            payload.update(record.extra_fields)
        return json.dumps(payload)


def _configure_logging(app: Flask):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    app.logger.handlers = [handler]
    app.logger.setLevel(getattr(logging, app.config["LOG_LEVEL"].upper(), logging.INFO))


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # In-memory Prometheus metric counters (also safe for multi-test isolation)
    app.metrics = {
        "http_requests_total": {},
        "http_request_duration_seconds_sum": 0.0,
        "http_request_duration_seconds_count": 0,
        "notes_created_total": 0,
        "notes_updated_total": 0,
        "notes_deleted_total": 0,
        "auth_logins_total": {"success": 0, "failure": 0},
    }

    _configure_logging(app)

    with app.app_context():
        init_db()

    app.teardown_appcontext(close_db)

    @app.before_request
    def _before_request():
        g.request_start_time = time.perf_counter()
        load_current_user()

    @app.after_request
    def _after_request(response):
        elapsed = time.perf_counter() - getattr(g, "request_start_time", time.perf_counter())
        key = (request.method, request.path, str(response.status_code))
        app.metrics["http_requests_total"][key] = app.metrics["http_requests_total"].get(key, 0) + 1
        app.metrics["http_request_duration_seconds_sum"] += elapsed
        app.metrics["http_request_duration_seconds_count"] += 1

        if request.path != "/metrics":
            app.logger.info(
                "http_request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": request.path,
                        "status": response.status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                        "env": app.config["APP_ENV"],
                        "deployment_color": app.config["DEPLOYMENT_COLOR"],
                    }
                },
            )
        return response

    # Register error handlers
    def _wants_json():
        return request.path.startswith("/api/") or (
            request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html
        )

    @app.errorhandler(400)
    def bad_request(err):
        msg = getattr(err, "description", "Bad request")
        if _wants_json():
            return jsonify({"error": msg, "status": 400}), 400
        return render_template("error.html", code=400, message=msg), 400

    @app.errorhandler(404)
    def not_found(err):
        if _wants_json():
            return jsonify({"error": "Resource not found", "status": 404}), 404
        return render_template("error.html", code=404, message="Page not found"), 404

    @app.errorhandler(405)
    def method_not_allowed(err):
        if _wants_json():
            return jsonify({"error": "Method not allowed", "status": 405}), 405
        return render_template("error.html", code=405, message="Method not allowed"), 405

    @app.errorhandler(500)
    def internal_error(err):
        app.logger.error(f"Unhandled error: {err}")
        if _wants_json():
            return jsonify({"error": "Internal server error", "status": 500}), 500
        return render_template("error.html", code=500, message="Internal server error"), 500

    from app.routes import bp
    app.register_blueprint(bp)

    return app
