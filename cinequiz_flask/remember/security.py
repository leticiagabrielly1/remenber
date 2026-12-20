"""Sessão, CSRF, cabeçalhos, limite de tentativas e decoradores de acesso."""
from __future__ import annotations

import re

import os
import secrets
import time
from functools import wraps

from flask import abort, flash, jsonify, redirect, request, session, url_for

from .config import AVATARS
from .db import db

# --------------------------------------------------------------- limite de tentativas (memória do processo)
_failed: dict[str, list[float]] = {}


def too_many_attempts(bucket, limit=5, window=600):
    now = time.time()
    attempts = [t for t in _failed.get(bucket, []) if now - t < window]
    _failed[bucket] = attempts
    return len(attempts) >= limit


def register_failure(bucket):
    _failed.setdefault(bucket, []).append(time.time())


def clear_failures():
    _failed.clear()


# --------------------------------------------------------------- CSRF
def ensure_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def wants_json():
    return bool(request.headers.get("X-Requested-With")) or request.is_json or request.accept_mimetypes.best == "application/json"


def csrf_protect():
    ensure_csrf()
    # Upload de vídeo: limite maior, mas só para quem já é administrador (evita abuso por anônimos).
    if request.method == "POST" and request.path.startswith("/admin/midia/") and admin_role():
        from flask import current_app
        request.max_content_length = current_app.config["MAX_VIDEO_BYTES"] + 8 * 1024 * 1024
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf_token", "")):
            if wants_json():
                return jsonify(ok=False, message="Sessão expirada. Recarregue a página."), 400
            abort(400)


def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.path.startswith(("/admin", "/api", "/perfis", "/conta")):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# --------------------------------------------------------------- usuário e perfil atuais
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    with db() as conn:
        row = conn.execute("SELECT id,name,email,active,role,email_verified FROM users WHERE id=?", (uid,)).fetchone()
    if not row or not row["active"]:
        session.pop("user_id", None)
        session.pop("profile_id", None)
        return None
    return row


def current_profile():
    uid, pid = session.get("user_id"), session.get("profile_id")
    if not uid or not pid:
        return None
    with db() as conn:
        row = conn.execute("SELECT * FROM profiles WHERE id=? AND user_id=?", (pid, uid)).fetchone()
    if not row:
        session.pop("profile_id", None)
        return None
    return row


def avatar_info(key):
    for k, emoji, grad in AVATARS:
        if k == key:
            return {"key": k, "emoji": emoji, "gradient": grad}
    return {"key": "astro", "emoji": AVATARS[0][1], "gradient": AVATARS[0][2]}


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            if wants_json():
                return jsonify(ok=False, message="Entre na sua conta para continuar."), 401
            flash("Entre na sua conta para continuar.", "info")
            return redirect(url_for("auth.login_page", next=request.full_path.rstrip("?") if request.method == "GET" else None))
        return fn(*args, **kwargs)
    return wrapped


def profile_required(fn):
    """Exige conta + perfil escolhido (dados de histórico/lista são sempre do perfil)."""
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_profile():
            if wants_json():
                return jsonify(ok=False, message="Escolha um perfil para continuar."), 409
            return redirect(url_for("profiles.select", next=request.full_path.rstrip("?") if request.method == "GET" else None))
        return fn(*args, **kwargs)
    return wrapped


# --------------------------------------------------------------- administração
PERMISSIONS = {
    "superadmin": {"content", "users", "settings", "logs", "roles", "backup"},
    "admin": {"content", "users", "logs"},
    "editor": {"content"},
}
ROLE_LABELS = {"superadmin": "Administrador principal", "admin": "Administrador", "editor": "Editor de conteúdo", "user": "Usuário"}


def admin_credentials_configured():
    return bool(os.environ.get("ADMIN_EMAIL") and os.environ.get("ADMIN_PASSWORD_HASH"))


def admin_role():
    """Papel administrativo vigente. Administradores de banco são revalidados a cada requisição."""
    role = session.get("admin_role")
    if role == "superadmin":
        return "superadmin" if admin_credentials_configured() else None
    if role in {"admin", "editor"}:
        with db() as conn:
            row = conn.execute("SELECT role,active FROM users WHERE id=?", (session.get("admin_user_id"),)).fetchone()
        if row and row["active"] and row["role"] == role:
            return role
        for k in ("admin_role", "admin_user_id", "admin_email"):
            session.pop(k, None)
    return None


def admin_required(perm="content"):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            role = admin_role()
            if not role:
                return redirect(url_for("admin.login", next=request.path if request.method == "GET" else None))
            if perm not in PERMISSIONS[role]:
                flash("Você não tem permissão para acessar esta área.", "error")
                return redirect(url_for("admin.dashboard"))
            return fn(*args, **kwargs)
        return wrapped
    return deco


def localtime(value, with_time=True):
    """Marca um horário UTC guardado no banco para o navegador exibir no fuso do visitante (ver app.js/admin.js).

    O texto dentro da tag é um reserva legível (em UTC) para quando o JavaScript estiver desligado."""
    from markupsafe import Markup
    if not value:
        return ""
    iso = str(value).strip().replace(" ", "T")
    if len(iso) == 10:
        iso += "T00:00:00"
    if not re.search(r"(Z|[+-]\d\d:?\d\d)$", iso):
        iso += "+00:00"
    shown = iso[:16].replace("T", " ") if with_time else iso[:10]
    return Markup('<time class="localtime" datetime="{}" data-local="{}">{}{}</time>').format(
        iso, "datetime" if with_time else "date", shown, " UTC" if with_time else "")
