from datetime import datetime, timezone
from flask import (
    Blueprint, Response, current_app, flash, g, jsonify,
    redirect, render_template, request, session, url_for
)
from app.auth import (
    authenticate_user, generate_auth_token,
    login_required_api, login_required_web, register_user
)
from app.db import check_db_health, execute_query, insert_returning_id

bp = Blueprint("notes", __name__)


def _serialize_note(row: dict) -> dict:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "title": row["title"],
        "content": row["content"],
        "category": row["category"],
        "is_pinned": bool(row["is_pinned"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _validate_note_payload(data: dict):
    if not isinstance(data, dict):
        return None, "Invalid JSON payload"
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    category = (data.get("category") or "General").strip() or "General"
    is_pinned = bool(data.get("is_pinned", False))

    if not title:
        return None, "Note title is required"
    if len(title) > 150:
        return None, "Note title must be 150 characters or fewer"
    if not content:
        return None, "Note content is required"
    if len(category) > 50:
        return None, "Category must be 50 characters or fewer"

    return {
        "title": title,
        "content": content,
        "category": category,
        "is_pinned": is_pinned,
    }, None


# ---------------------------------------------------------------------------
# Web UI Routes
# ---------------------------------------------------------------------------
@bp.route("/")
@login_required_web
def index():
    return render_template(
        "dashboard.html",
        user=g.current_user,
        app_name=current_app.config["APP_NAME"],
        app_version=current_app.config["APP_VERSION"],
        deployment_color=current_app.config["DEPLOYMENT_COLOR"],
    )


@bp.route("/login", methods=["GET", "POST"])
def login_page():
    if g.current_user is not None:
        return redirect(url_for("notes.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = authenticate_user(username, password)
        if not user:
            current_app.metrics["auth_logins_total"]["failure"] += 1
            flash("Invalid username/email or password.", "error")
            return render_template("login.html", mode="login"), 401

        current_app.metrics["auth_logins_total"]["success"] += 1
        session["user_id"] = user["id"]
        return redirect(url_for("notes.index"))

    return render_template("login.html", mode="login")


@bp.route("/register", methods=["GET", "POST"])
def register_page():
    if g.current_user is not None:
        return redirect(url_for("notes.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""

        if len(username) < 3 or "@" not in email or len(password) < 6:
            flash("Provide a username (3+ chars), valid email, and password (6+ chars).", "error")
            return render_template("login.html", mode="register"), 400

        user, err = register_user(username, email, password)
        if err:
            flash(err, "error")
            return render_template("login.html", mode="register"), 409

        session["user_id"] = user["id"]
        return redirect(url_for("notes.index"))

    return render_template("login.html", mode="register")


@bp.route("/logout", methods=["POST", "GET"])
def logout_page():
    session.clear()
    return redirect(url_for("notes.login_page"))


# ---------------------------------------------------------------------------
# REST APIs — Authentication
# ---------------------------------------------------------------------------
@bp.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters", "status": 400}), 400
    if "@" not in email:
        return jsonify({"error": "Valid email address is required", "status": 400}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters", "status": 400}), 400

    user, err = register_user(username, email, password)
    if err:
        return jsonify({"error": err, "status": 409}), 409

    token = generate_auth_token(user["id"], user["username"])
    session["user_id"] = user["id"]
    return jsonify({"user": user, "token": token}), 201


@bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username and password are required", "status": 400}), 400

    user = authenticate_user(username, password)
    if not user:
        current_app.metrics["auth_logins_total"]["failure"] += 1
        return jsonify({"error": "Invalid credentials", "status": 401}), 401

    current_app.metrics["auth_logins_total"]["success"] += 1
    token = generate_auth_token(user["id"], user["username"])
    session["user_id"] = user["id"]
    return jsonify({"user": user, "token": token}), 200


@bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out successfully"}), 200


@bp.route("/api/auth/me", methods=["GET"])
@login_required_api
def api_me():
    return jsonify({"user": g.current_user}), 200


# ---------------------------------------------------------------------------
# REST APIs — Notes CRUD
# ---------------------------------------------------------------------------
@bp.route("/api/notes", methods=["GET"])
@login_required_api
def api_list_notes():
    search = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()

    query = "SELECT * FROM notes WHERE user_id = ?"
    params = [g.current_user["id"]]

    if category and category.lower() != "all":
        query += " AND category = ?"
        params.append(category)

    if search:
        query += " AND (LOWER(title) LIKE ? OR LOWER(content) LIKE ?)"
        like = f"%{search.lower()}%"
        params.extend([like, like])

    query += " ORDER BY is_pinned DESC, updated_at DESC"
    rows = execute_query(query, tuple(params), fetchall=True) or []
    return jsonify({"notes": [_serialize_note(r) for r in rows], "count": len(rows)}), 200


@bp.route("/api/notes", methods=["POST"])
@login_required_api
def api_create_note():
    data = request.get_json(silent=True)
    cleaned, err = _validate_note_payload(data)
    if err:
        return jsonify({"error": err, "status": 400}), 400

    now = datetime.now(timezone.utc).isoformat()
    pinned_val = bool(cleaned["is_pinned"])
    if getattr(g, "db_backend", "sqlite") == "sqlite":
        pinned_val = 1 if cleaned["is_pinned"] else 0

    note_id = insert_returning_id(
        """
        INSERT INTO notes (user_id, title, content, category, is_pinned, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (g.current_user["id"], cleaned["title"], cleaned["content"], cleaned["category"], pinned_val, now, now)
    )
    row = execute_query("SELECT * FROM notes WHERE id = ?", (note_id,), fetchone=True)
    current_app.metrics["notes_created_total"] += 1
    return jsonify({"note": _serialize_note(row)}), 201


@bp.route("/api/notes/<int:note_id>", methods=["GET"])
@login_required_api
def api_get_note(note_id: int):
    row = execute_query(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, g.current_user["id"]),
        fetchone=True
    )
    if not row:
        return jsonify({"error": "Note not found", "status": 404}), 404
    return jsonify({"note": _serialize_note(row)}), 200


@bp.route("/api/notes/<int:note_id>", methods=["PUT", "PATCH"])
@login_required_api
def api_update_note(note_id: int):
    existing = execute_query(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, g.current_user["id"]),
        fetchone=True
    )
    if not existing:
        return jsonify({"error": "Note not found", "status": 404}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON payload", "status": 400}), 400

    merged = {
        "title": data.get("title", existing["title"]),
        "content": data.get("content", existing["content"]),
        "category": data.get("category", existing["category"]),
        "is_pinned": data.get("is_pinned", bool(existing["is_pinned"])),
    }
    cleaned, err = _validate_note_payload(merged)
    if err:
        return jsonify({"error": err, "status": 400}), 400

    now = datetime.now(timezone.utc).isoformat()
    pinned_val = bool(cleaned["is_pinned"])
    if getattr(g, "db_backend", "sqlite") == "sqlite":
        pinned_val = 1 if cleaned["is_pinned"] else 0

    execute_query(
        """
        UPDATE notes
        SET title = ?, content = ?, category = ?, is_pinned = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (cleaned["title"], cleaned["content"], cleaned["category"], pinned_val, now, note_id, g.current_user["id"]),
        commit=True
    )
    updated = execute_query("SELECT * FROM notes WHERE id = ?", (note_id,), fetchone=True)
    current_app.metrics["notes_updated_total"] += 1
    return jsonify({"note": _serialize_note(updated)}), 200


@bp.route("/api/notes/<int:note_id>", methods=["DELETE"])
@login_required_api
def api_delete_note(note_id: int):
    existing = execute_query(
        "SELECT id FROM notes WHERE id = ? AND user_id = ?",
        (note_id, g.current_user["id"]),
        fetchone=True
    )
    if not existing:
        return jsonify({"error": "Note not found", "status": 404}), 404

    execute_query(
        "DELETE FROM notes WHERE id = ? AND user_id = ?",
        (note_id, g.current_user["id"]),
        commit=True
    )
    current_app.metrics["notes_deleted_total"] += 1
    return jsonify({"message": "Note deleted", "id": note_id}), 200


# ---------------------------------------------------------------------------
# Health, Readiness, and Prometheus Metrics Endpoints
# ---------------------------------------------------------------------------
@bp.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy",
        "app": current_app.config["APP_NAME"],
        "version": current_app.config["APP_VERSION"],
        "deployment_color": current_app.config["DEPLOYMENT_COLOR"],
    }), 200


@bp.route("/ready", methods=["GET"])
def ready():
    db_ok = check_db_health()
    status_code = 200 if db_ok else 503
    return jsonify({
        "status": "ready" if db_ok else "unavailable",
        "database": "connected" if db_ok else "disconnected",
    }), status_code


@bp.route("/metrics", methods=["GET"])
def metrics():
    m = current_app.metrics
    lines = [
        "# HELP http_requests_total Total HTTP requests processed by CloudNotes",
        "# TYPE http_requests_total counter",
    ]
    for (method, path, status), count in sorted(m["http_requests_total"].items()):
        lines.append(f'http_requests_total{{method="{method}",path="{path}",status="{status}"}} {count}')

    lines.extend([
        "# HELP http_request_duration_seconds_sum Cumulative HTTP request duration in seconds",
        "# TYPE http_request_duration_seconds_sum counter",
        f'http_request_duration_seconds_sum {m["http_request_duration_seconds_sum"]:.6f}',
        "# HELP http_request_duration_seconds_count Total HTTP requests timed",
        "# TYPE http_request_duration_seconds_count counter",
        f'http_request_duration_seconds_count {m["http_request_duration_seconds_count"]}',
        "# HELP notes_created_total Total notes created",
        "# TYPE notes_created_total counter",
        f'notes_created_total {m["notes_created_total"]}',
        "# HELP notes_updated_total Total notes updated",
        "# TYPE notes_updated_total counter",
        f'notes_updated_total {m["notes_updated_total"]}',
        "# HELP notes_deleted_total Total notes deleted",
        "# TYPE notes_deleted_total counter",
        f'notes_deleted_total {m["notes_deleted_total"]}',
        "# HELP auth_logins_total Total login attempts by outcome",
        "# TYPE auth_logins_total counter",
        f'auth_logins_total{{outcome="success"}} {m["auth_logins_total"]["success"]}',
        f'auth_logins_total{{outcome="failure"}} {m["auth_logins_total"]["failure"]}',
    ])
    return Response("\n".join(lines) + "\n", mimetype="text/plain; version=0.0.4; charset=utf-8")
