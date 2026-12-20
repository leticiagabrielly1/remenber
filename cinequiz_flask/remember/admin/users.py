"""Gerenciamento de usuários, perfis e permissões."""
from __future__ import annotations

from flask import abort, flash, redirect, render_template, request, session, url_for

from .. import catalog as cat
from ..db import db
from ..security import ROLE_LABELS, admin_required
from ..settings import log_action
from . import bp


@bp.get("/usuarios")
@admin_required("users")
def users():
    q, role = request.args.get("q", "").strip().lower(), request.args.get("papel", "")
    with db() as conn:
        rows = conn.execute("""SELECT u.id,u.name,u.email,u.active,u.role,u.created_at,u.last_login_at,u.email_verified,
                               (SELECT COUNT(*) FROM profiles p WHERE p.user_id=u.id) AS profiles FROM users u ORDER BY u.id DESC""").fetchall()
    if q:
        rows = [r for r in rows if q in r["name"].lower() or q in r["email"].lower()]
    if role in {"user", "editor", "admin"}:
        rows = [r for r in rows if r["role"] == role]
    return render_template("admin/users.html", users=rows, q=request.args.get("q", ""), role=role)


@bp.get("/usuarios/<int:uid>")
@admin_required("users")
def user_detail(uid):
    with db() as conn:
        user = conn.execute("SELECT id,name,email,active,role,created_at,last_login_at,email_verified FROM users WHERE id=?", (uid,)).fetchone() or abort(404)
        by_id = cat.items_by_id(cat.load_items(conn, include_hidden=True))
        profiles = []
        for p in conn.execute("SELECT * FROM profiles WHERE user_id=? ORDER BY id", (uid,)).fetchall():
            pick = lambda q: [by_id[r[0]] for r in conn.execute(q, (p["id"],)) if r[0] in by_id]
            profiles.append({"p": p,
                             "history": [(by_id[r[0]], r[1][:16].replace("T", " ")) for r in conn.execute(
                                 "SELECT content_id, watched_at FROM history WHERE profile_id=? ORDER BY watched_at DESC LIMIT 15", (p["id"],)) if r[0] in by_id],
                             "likes": pick("SELECT content_id FROM likes WHERE profile_id=? ORDER BY created_at DESC LIMIT 15"),
                             "list": pick("SELECT content_id FROM my_list WHERE profile_id=? ORDER BY added_at DESC LIMIT 15"),
                             "ratings": conn.execute("SELECT COUNT(*) FROM profile_ratings WHERE profile_id=?", (p["id"],)).fetchone()[0]})
        quiz = conn.execute("SELECT COALESCE(MAX(score),0), COUNT(*) FROM quiz_results WHERE user_id=?", (uid,)).fetchone()
    return render_template("admin/user_detail.html", u=user, profiles=profiles, quiz=quiz, roles=ROLE_LABELS)


@bp.post("/usuarios/<int:uid>/bloquear")
@admin_required("users")
def user_toggle(uid):
    with db() as conn:
        row = conn.execute("SELECT active,name,role FROM users WHERE id=?", (uid,)).fetchone() or abort(404)
        if row["role"] == "admin" and session.get("admin_role") != "superadmin":
            flash("Só o administrador principal pode bloquear outro administrador.", "error")
            return redirect(url_for("admin.users"))
        if session.get("admin_user_id") == uid:
            flash("Você não pode bloquear a própria conta.", "error")
            return redirect(url_for("admin.users"))
        conn.execute("UPDATE users SET active=? WHERE id=?", (0 if row["active"] else 1, uid))
    log_action("desbloquear usuário" if not row["active"] else "bloquear usuário", f"user:{uid}", row["name"])
    flash(f"Conta de {row['name']} {'bloqueada' if row['active'] else 'desbloqueada'}.", "success")
    return redirect(request.form.get("next") if (request.form.get("next") or "").startswith("/admin/") else url_for("admin.users"))


@bp.post("/usuarios/<int:uid>/excluir")
@admin_required("users")
def user_delete(uid):
    with db() as conn:
        row = conn.execute("SELECT name,email,role FROM users WHERE id=?", (uid,)).fetchone() or abort(404)
        if session.get("admin_user_id") == uid:
            flash("Você não pode excluir a própria conta.", "error")
        elif row["role"] in {"admin", "editor"} and session.get("admin_role") != "superadmin":
            flash("Só o administrador principal pode excluir contas administrativas.", "error")
        elif request.form.get("confirm_email", "").strip().lower() != row["email"]:
            flash("Para excluir, digite o e-mail da conta exatamente como aparece.", "error")
            return redirect(url_for("admin.user_detail", uid=uid))
        else:
            conn.execute("DELETE FROM chat_messages WHERE user_id=?", (uid,))
            conn.execute("DELETE FROM quiz_results WHERE user_id=?", (uid,))
            conn.execute("DELETE FROM favorites WHERE user_id=?", (uid,))
            conn.execute("DELETE FROM reset_codes WHERE email=?", (row["email"],))
            conn.execute("DELETE FROM users WHERE id=?", (uid,))      # perfis e dados dos perfis saem em cascata
            log_action("excluir usuário", f"user:{uid}", row["email"])
            flash(f"Conta de {row['name']} excluída, com perfis e históricos.", "success")
    return redirect(url_for("admin.users"))


@bp.post("/usuarios/<int:uid>/papel")
@admin_required("roles")
def user_role(uid):
    role = request.form.get("role", "")
    if role not in {"user", "editor", "admin"}:
        abort(400)
    with db() as conn:
        row = conn.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone() or abort(404)
        conn.execute("UPDATE users SET role=? WHERE id=?", (role, uid))
    log_action("alterar permissão", f"user:{uid}", f"{row['name']} → {role}")
    flash(f"Permissão de {row['name']}: {ROLE_LABELS[role]}.", "success")
    return redirect(url_for("admin.user_detail", uid=uid))
