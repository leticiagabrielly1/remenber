"""Painel administrativo: login próprio, permissões por papel, dashboard."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from ..db import db
from ..security import (admin_credentials_configured, admin_required, admin_role, register_failure, too_many_attempts)
from ..settings import log_action
from ..util import safe_next, utcnow

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if admin_role():
        return redirect(url_for("admin.dashboard"))
    configured = admin_credentials_configured()
    if request.method == "POST":
        bucket = f"admin:{request.remote_addr}"
        if too_many_attempts(bucket):
            flash("Muitas tentativas. Aguarde 10 minutos e tente novamente.", "error")
            return render_template("admin/login.html", configured=configured), 429
        email, password = request.form.get("email", "").strip().lower(), request.form.get("password", "")
        expected, password_hash = os.environ.get("ADMIN_EMAIL", "").strip().lower(), os.environ.get("ADMIN_PASSWORD_HASH", "")
        role = user_id = None
        if configured and secrets.compare_digest(email, expected) and check_password_hash(password_hash, password):
            role = "superadmin"
        else:   # administradores/editores cadastrados no banco (promovidos pelo administrador principal)
            with db() as conn:
                row = conn.execute("SELECT id,password_hash,role,active FROM users WHERE email=?", (email,)).fetchone()
            if row and row["active"] and row["role"] in {"admin", "editor"} and check_password_hash(row["password_hash"], password):
                role, user_id = row["role"], row["id"]
        if not role:
            register_failure(bucket)
            flash("Credenciais inválidas ou sem permissão administrativa.", "error")
            return render_template("admin/login.html", configured=configured), 401
        keep = {k: session[k] for k in ("user_id", "profile_id") if k in session}
        session.clear()
        session.update(keep)
        session.update(admin_role=role, admin_email=email, admin_user_id=user_id)
        session.permanent = True
        log_action("login", email, f"papel: {role}")
        return redirect(safe_next(request.form.get("next") or request.args.get("next"), url_for("admin.dashboard")))
    return render_template("admin/login.html", configured=configured)


@bp.route("/sair", methods=["GET", "POST"])
def logout():
    for k in ("admin_role", "admin_email", "admin_user_id"):
        session.pop(k, None)
    flash("Sessão administrativa encerrada.", "info")
    return redirect(url_for("admin.login"))


def _days(n):
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=i)).isoformat() for i in range(n - 1, -1, -1)]


@bp.get("/")
@bp.get("/estatisticas")   # endereço já usado no projeto original (alias: só entra para quem digita o endereço antigo)
@bp.get("/dashboard")      # o decorador mais próximo da função é registrado primeiro: é o endereço que url_for devolve
@admin_required("content")
def dashboard():
    from .. import catalog as cat
    days = _days(30)
    since = days[0]
    with db() as conn:
        one = lambda q, *a: conn.execute(q, a).fetchone()[0]
        stats = {
            "users": one("SELECT COUNT(*) FROM users"), "profiles": one("SELECT COUNT(*) FROM profiles"),
            "movies": one("SELECT COUNT(*) FROM movies"), "series": one("SELECT COUNT(*) FROM series"),
            "episodes": one("SELECT COUNT(*) FROM episodes"), "seasons": one("SELECT COUNT(*) FROM seasons"),
            "views": one("SELECT COUNT(*) FROM views"),
            "published": one("SELECT COUNT(*) FROM movies WHERE published=1") + one("SELECT COUNT(*) FROM series WHERE published=1"),
            "drafts": one("SELECT COUNT(*) FROM movies WHERE published=0") + one("SELECT COUNT(*) FROM series WHERE published=0"),
            "active_users": one("""SELECT COUNT(DISTINCT p.user_id) FROM views v JOIN profiles p ON p.id=v.profile_id WHERE v.viewed_at>=?""", since),
            "views_30": one("SELECT COUNT(*) FROM views WHERE viewed_at>=?", since),
        }
        signups = {r[0]: r[1] for r in conn.execute("SELECT substr(created_at,1,10), COUNT(*) FROM users GROUP BY 1")}
        base = one("SELECT COUNT(*) FROM users WHERE substr(created_at,1,10)<?", since)
        growth, running = [], base
        for d in days:
            running += signups.get(d, 0)
            growth.append(running)
        vday = {r[0]: r[1] for r in conn.execute("SELECT substr(viewed_at,1,10), COUNT(*) FROM views WHERE viewed_at>=? GROUP BY 1", (since,))}
        by_id = cat.items_by_id(cat.load_items(conn, include_hidden=True))
        top_viewed = [(by_id[r[0]], r[1]) for r in conn.execute("SELECT content_id, COUNT(*) c FROM views GROUP BY 1 ORDER BY c DESC LIMIT 8") if r[0] in by_id]
        top_liked = [(by_id[r[0]], r[1]) for r in conn.execute("SELECT content_id, COUNT(*) c FROM likes GROUP BY 1 ORDER BY c DESC LIMIT 8") if r[0] in by_id]
        genres = [(r[0], r[1]) for r in conn.execute("SELECT genre, COUNT(*) c FROM views WHERE genre!='' GROUP BY 1 ORDER BY c DESC LIMIT 8")]
        recent_users = conn.execute("SELECT id,name,email,created_at,active FROM users ORDER BY id DESC LIMIT 6").fetchall()
        recent_items = sorted(cat.load_items(conn, include_hidden=True), key=lambda i: i["created_at"], reverse=True)[:6]
    charts = {"growth": {"labels": [d[5:] for d in days], "values": growth},
              "views": {"labels": [d[5:] for d in days], "values": [vday.get(d, 0) for d in days]},
              "popular": {"labels": [i["title"] for i, _ in top_viewed], "values": [c for _, c in top_viewed]},
              "genres": {"labels": [g for g, _ in genres], "values": [c for _, c in genres]}}
    return render_template("admin/dashboard.html", stats=stats, charts=charts, top_viewed=top_viewed, top_liked=top_liked,
                           recent_users=recent_users, recent_items=recent_items)


from . import content, curation, users, system  # noqa: E402,F401  (registram as rotas)
