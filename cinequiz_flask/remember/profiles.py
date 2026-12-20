"""Perfis individuais (até 5 por conta)."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .config import AVATARS, AVATAR_KEYS, MAX_PROFILES
from .db import db
from .security import login_required
from .util import safe_next, utcnow

bp = Blueprint("profiles", __name__)


def _own_profiles(conn):
    return conn.execute("SELECT * FROM profiles WHERE user_id=? ORDER BY id", (session["user_id"],)).fetchall()


@bp.get("/perfis")
@login_required
def select():
    with db() as conn:
        profiles = _own_profiles(conn)
    return render_template("profiles/select.html", profiles=profiles, next=safe_next(request.args.get("next"), ""), max_profiles=MAX_PROFILES)


@bp.post("/perfis/<int:pid>/selecionar")
@login_required
def choose(pid):
    with db() as conn:
        row = conn.execute("SELECT id FROM profiles WHERE id=? AND user_id=?", (pid, session["user_id"])).fetchone()
    if not row:
        flash("Perfil não encontrado.", "error")
        return redirect(url_for("profiles.select"))
    session["profile_id"] = pid
    return redirect(safe_next(request.form.get("next"), url_for("browse.home")))


@bp.get("/perfis/trocar")
@login_required
def switch():
    session.pop("profile_id", None)
    return redirect(url_for("profiles.select"))


@bp.get("/perfis/gerenciar")
@login_required
def manage():
    with db() as conn:
        profiles = _own_profiles(conn)
    editing = request.args.get("editar", type=int)
    return render_template("profiles/manage.html", profiles=profiles, avatars=AVATARS, max_profiles=MAX_PROFILES,
                           editing=editing, creating=bool(request.args.get("novo")))


def _read_form():
    name = request.form.get("name", "").strip()
    avatar = request.form.get("avatar", "")
    errors = []
    if not 1 <= len(name) <= 30:
        errors.append("Informe um nome de até 30 caracteres.")
    if avatar not in AVATAR_KEYS:
        errors.append("Escolha um avatar.")
    return name, avatar, 1 if request.form.get("is_kid") else 0, errors


@bp.post("/perfis/novo")
@login_required
def create():
    name, avatar, kid, errors = _read_form()
    with db() as conn:
        if conn.execute("SELECT COUNT(*) FROM profiles WHERE user_id=?", (session["user_id"],)).fetchone()[0] >= MAX_PROFILES:
            errors.append(f"Cada conta pode ter no máximo {MAX_PROFILES} perfis.")
        if not errors:
            conn.execute("INSERT INTO profiles(user_id,name,avatar,is_kid,created_at) VALUES(?,?,?,?,?)",
                         (session["user_id"], name, avatar, kid, utcnow()))
    for e in errors:
        flash(e, "error")
    if not errors:
        flash(f"Perfil “{name}” criado.", "success")
    return redirect(url_for("profiles.manage"))


@bp.post("/perfis/<int:pid>/editar")
@login_required
def edit(pid):
    name, avatar, kid, errors = _read_form()
    with db() as conn:
        row = conn.execute("SELECT id FROM profiles WHERE id=? AND user_id=?", (pid, session["user_id"])).fetchone()
        if not row:
            errors.append("Perfil não encontrado.")
        if not errors:
            conn.execute("UPDATE profiles SET name=?, avatar=?, is_kid=? WHERE id=?", (name, avatar, kid, pid))
    for e in errors:
        flash(e, "error")
    if not errors:
        flash("Perfil atualizado.", "success")
    return redirect(url_for("profiles.manage"))


@bp.post("/perfis/<int:pid>/excluir")
@login_required
def delete(pid):
    with db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM profiles WHERE user_id=?", (session["user_id"],)).fetchone()[0]
        row = conn.execute("SELECT id,name FROM profiles WHERE id=? AND user_id=?", (pid, session["user_id"])).fetchone()
        if not row:
            flash("Perfil não encontrado.", "error")
        elif total <= 1:
            flash("A conta precisa ter pelo menos um perfil.", "error")
        else:
            conn.execute("DELETE FROM profiles WHERE id=?", (pid,))   # histórico, lista, curtidas e progresso saem em cascata
            if session.get("profile_id") == pid:
                session.pop("profile_id", None)
            flash(f"Perfil “{row['name']}” excluído, com seu histórico.", "success")
    return redirect(url_for("profiles.manage"))
