"""Cadastro, login, recuperação e alteração de senha, verificação de e-mail."""
from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .config import AVATAR_KEYS
from .db import db
from .security import clear_failures, current_user, login_required, register_failure, too_many_attempts
from .settings import get_setting
from .util import safe_next, send_email, utcnow, valid_email

bp = Blueprint("auth", __name__)
MIN_PASSWORD = 8


def _password_problem(password):
    if len(password) < MIN_PASSWORD:
        return f"A senha precisa ter pelo menos {MIN_PASSWORD} caracteres."
    if password.isdigit() or password.isalpha():
        return "Use letras e números na senha."
    return None


def _send_verification(email, token):
    link = url_for("auth.verify_email", token=token, _external=True)
    try:
        send_email(email, "Confirme seu e-mail no Remember", f"Bem-vindo ao Remember! Confirme seu e-mail: {link}")
    except Exception:
        current_app.logger.exception("Falha ao enviar e-mail de confirmação")


@bp.route("/entrar", methods=["GET", "POST"])
def login_page():
    nxt = safe_next(request.values.get("next"), "")
    if request.method == "GET":
        if current_user():
            return redirect(url_for("profiles.select"))
        return render_template("auth/login.html", next=nxt)
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    bucket = f"user:{request.remote_addr}"
    if too_many_attempts(bucket):
        flash("Muitas tentativas. Aguarde alguns minutos e tente de novo.", "error")
        return render_template("auth/login.html", next=nxt, email=email), 429
    with db() as conn:
        row = conn.execute("SELECT id,password_hash,active FROM users WHERE email=?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        register_failure(bucket)
        flash("E-mail ou senha não conferem.", "error")
        return render_template("auth/login.html", next=nxt, email=email), 401
    if not row["active"]:
        flash("Esta conta está bloqueada. Fale com a administração.", "error")
        return render_template("auth/login.html", next=nxt, email=email), 403
    remember = bool(request.form.get("remember"))
    admin_keys = {k: session[k] for k in ("admin_role", "admin_user_id", "admin_email") if k in session}
    session.clear()
    session.update(admin_keys)
    session["user_id"] = row["id"]
    session.permanent = remember
    with db() as conn:
        conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (utcnow(), row["id"]))
    return redirect(url_for("profiles.select", next=nxt or None))


@bp.route("/cadastro", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        if current_user():
            return redirect(url_for("profiles.select"))
        return render_template("auth/register.html", form={})
    form = request.form
    name, email = form.get("name", "").strip(), form.get("email", "").strip().lower()
    password, confirm = form.get("password", ""), form.get("password2", form.get("password", ""))
    errors = []
    if get_setting("allow_registration") != "1":
        errors.append("Novos cadastros estão temporariamente fechados.")
    if len(name) < 2 or len(name) > 60:
        errors.append("Informe seu nome (2 a 60 caracteres).")
    if not valid_email(email):
        errors.append("Informe um e-mail válido, como nome@exemplo.com.")
    problem = _password_problem(password)
    if problem:
        errors.append(problem)
    if password != confirm:
        errors.append("As senhas não coincidem.")
    if errors:
        for e in errors:
            flash(e, "error")
        return render_template("auth/register.html", form=form), 422
    token = secrets.token_urlsafe(24)
    try:
        with db() as conn:
            uid = conn.execute(
                "INSERT INTO users(name,email,password_hash,remember,created_at,verify_token,email_verified) VALUES(?,?,?,?,?,?,0)",
                (name, email, generate_password_hash(password), 1 if form.get("remember") else 0, utcnow(), token)).lastrowid
            conn.execute("INSERT INTO profiles(user_id,name,avatar,is_kid,created_at) VALUES(?,?,?,0,?)",
                         (uid, name.split(" ")[0][:30], AVATAR_KEYS[uid % len(AVATAR_KEYS)], utcnow()))
    except sqlite3.IntegrityError:
        flash("Esse e-mail já tem uma conta. Entre ou recupere sua senha.", "error")
        return render_template("auth/register.html", form=form), 409
    _send_verification(email, token)
    admin_keys = {k: session[k] for k in ("admin_role", "admin_user_id", "admin_email") if k in session}
    session.clear()
    session.update(admin_keys)
    session["user_id"] = uid
    session.permanent = bool(form.get("remember"))
    flash("Conta criada! Enviamos um link para confirmar seu e-mail.", "success")
    return redirect(url_for("profiles.select"))


@bp.route("/sair", methods=["GET", "POST"])
def logout():
    for k in ("user_id", "profile_id", "reset_email"):
        session.pop(k, None)
    flash("Você saiu da conta.", "info")
    return redirect(url_for("browse.home"))


@bp.get("/verificar-email/<token>")
def verify_email(token):
    with db() as conn:
        row = conn.execute("SELECT id FROM users WHERE verify_token=? AND verify_token!=''", (token,)).fetchone()
        if row:
            conn.execute("UPDATE users SET email_verified=1, verify_token='' WHERE id=?", (row["id"],))
    flash("E-mail confirmado. Obrigado!" if row else "Link de confirmação inválido ou já utilizado.", "success" if row else "error")
    return redirect(url_for("profiles.select") if current_user() else url_for("auth.login_page"))


@bp.post("/conta/reenviar-verificacao")
@login_required
def resend_verification():
    user = current_user()
    token = secrets.token_urlsafe(24)
    with db() as conn:
        conn.execute("UPDATE users SET verify_token=? WHERE id=? AND email_verified=0", (token, user["id"]))
    if not user["email_verified"]:
        _send_verification(user["email"], token)
    flash("Se o e-mail ainda não estava confirmado, enviamos um novo link.", "info")
    return redirect(request.referrer or url_for("auth.account"))


@bp.get("/conta")
@login_required
def account():
    with db() as conn:
        n = conn.execute("SELECT COUNT(*) FROM profiles WHERE user_id=?", (session["user_id"],)).fetchone()[0]
    return render_template("auth/account.html", profile_count=n)


@bp.post("/conta/senha")
@login_required
def change_password():
    current, new, confirm = (request.form.get(k, "") for k in ("current_password", "new_password", "new_password2"))
    with db() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id=?", (session["user_id"],)).fetchone()
    bucket = f"pwd:{session['user_id']}"
    if too_many_attempts(bucket):
        flash("Muitas tentativas. Aguarde alguns minutos.", "error")
    elif not check_password_hash(row["password_hash"], current):
        register_failure(bucket)
        flash("A senha atual não confere.", "error")
    elif _password_problem(new):
        flash(_password_problem(new), "error")
    elif new != confirm:
        flash("A confirmação da nova senha não coincide.", "error")
    else:
        with db() as conn:
            conn.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), session["user_id"]))
        flash("Senha alterada com sucesso.", "success")
    return redirect(url_for("auth.account"))


# ------------------------------------------------------------------ recuperação de senha
@bp.route("/recuperar", methods=["GET", "POST"])
def request_reset():
    if request.method == "GET":
        return render_template("auth/reset_request.html")
    email = request.form.get("email", "").strip().lower()
    session["reset_email"] = email   # a resposta nunca revela se o e-mail existe
    if too_many_attempts(f"resetreq:{request.remote_addr}", limit=8):
        flash("Muitas solicitações. Aguarde alguns minutos.", "error")
        return redirect(url_for("auth.request_reset"))
    register_failure(f"resetreq:{request.remote_addr}")
    with db() as conn:
        account = conn.execute("SELECT id FROM users WHERE email=? AND active=1", (email,)).fetchone()
        if account:
            code = f"{secrets.randbelow(1000000):06d}"
            expires = datetime.now(timezone.utc).timestamp() + 900
            conn.execute("INSERT OR REPLACE INTO reset_codes(email,code_hash,expires_at) VALUES(?,?,?)",
                         (email, generate_password_hash(code), str(expires)))
            try:
                send_email(email, "Código para recuperar sua conta Remember", f"Seu código de recuperação é {code}. Ele expira em 15 minutos.")
            except Exception:
                current_app.logger.exception("Falha ao enviar o código")
                flash("Não conseguimos enviar o código agora. Verifique a configuração de e-mail do servidor.", "error")
                return redirect(url_for("auth.request_reset"))
    import os
    where = "Enviamos um código para o e-mail cadastrado." if os.environ.get("SMTP_HOST") else "No modo local, o código aparece no terminal do Flask."
    flash(f"Se o e-mail estiver cadastrado, {where[0].lower() + where[1:]}", "info")
    return redirect(url_for("auth.confirm_reset"))


@bp.route("/recuperar/confirmar", methods=["GET", "POST"])
def confirm_reset():
    if request.method == "GET":
        return render_template("auth/reset_confirm.html")
    email = session.get("reset_email", "")
    code, password = request.form.get("code", "").strip(), request.form.get("password", "")
    bucket = f"resetcode:{email}"
    if too_many_attempts(bucket):
        flash("Muitas tentativas de código. Solicite um novo código mais tarde.", "error")
        return redirect(url_for("auth.request_reset"))
    with db() as conn:
        row = conn.execute("SELECT code_hash,expires_at FROM reset_codes WHERE email=?", (email,)).fetchone()
        valid = bool(row and check_password_hash(row["code_hash"], code) and float(row["expires_at"]) > datetime.now(timezone.utc).timestamp())
        if valid and not _password_problem(password):
            conn.execute("UPDATE users SET password_hash=? WHERE email=?", (generate_password_hash(password), email))
            conn.execute("DELETE FROM reset_codes WHERE email=?", (email,))
    if not valid:
        register_failure(bucket)
        flash("Código inválido ou vencido.", "error")
        return redirect(url_for("auth.confirm_reset"))
    if _password_problem(password):
        flash(_password_problem(password), "error")
        return redirect(url_for("auth.confirm_reset"))
    session.pop("reset_email", None)
    clear_failures()
    flash("Senha atualizada. Entre com a nova senha.", "success")
    return redirect(url_for("auth.login_page"))
