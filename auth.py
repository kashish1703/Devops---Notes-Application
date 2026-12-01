from datetime import datetime, timezone
from functools import wraps
from flask import current_app, g, jsonify, redirect, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash
from app.db import execute_query, insert_returning_id


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="notes-auth-token")


def generate_auth_token(user_id: int, username: str) -> str:
    """Issue a signed bearer token for REST API clients."""
    return _serializer().dumps({"user_id": user_id, "username": username})


def verify_auth_token(token: str):
    """Validate signed bearer token and return payload or None."""
    try:
        ttl = current_app.config.get("TOKEN_TTL_SECONDS", 86400)
        return _serializer().loads(token, max_age=ttl)
    except (BadSignature, SignatureExpired):
        return None


def register_user(username: str, email: str, password: str):
    """Create a new user with PBKDF2 password hashing."""
    existing = execute_query(
        "SELECT id FROM users WHERE username = ? OR email = ?",
        (username, email),
        fetchone=True
    )
    if existing:
        return None, "Username or email already exists"

    now = datetime.now(timezone.utc).isoformat()
    pw_hash = generate_password_hash(password)
    user_id = insert_returning_id(
        "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (username, email, pw_hash, now)
    )
    return {"id": user_id, "username": username, "email": email, "created_at": now}, None


def authenticate_user(username_or_email: str, password: str):
    """Verify user credentials and return user dict without password hash."""
    user = execute_query(
        "SELECT id, username, email, password_hash, created_at FROM users WHERE username = ? OR email = ?",
        (username_or_email, username_or_email),
        fetchone=True
    )
    if not user or not check_password_hash(user["password_hash"], password):
        return None
    user.pop("password_hash", None)
    return user


def load_current_user():
    """Populate g.current_user from Bearer token or Flask session cookie."""
    g.current_user = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        payload = verify_auth_token(token)
        if payload:
            user = execute_query(
                "SELECT id, username, email, created_at FROM users WHERE id = ?",
                (payload["user_id"],),
                fetchone=True
            )
            g.current_user = user
            return

    user_id = session.get("user_id")
    if user_id is not None:
        user = execute_query(
            "SELECT id, username, email, created_at FROM users WHERE id = ?",
            (user_id,),
            fetchone=True
        )
        g.current_user = user


def login_required_api(fn):
    """Protect REST API endpoints requiring authentication."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if g.current_user is None:
            return jsonify({"error": "Authentication required", "status": 401}), 401
        return fn(*args, **kwargs)
    return wrapper


def login_required_web(fn):
    """Protect HTML web views requiring authentication."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if g.current_user is None:
            return redirect(url_for("notes.login_page"))
        return fn(*args, **kwargs)
    return wrapper
