"""Quiz de cinema, salas de conversa e página de acessibilidade (portados do Remember original)."""
from __future__ import annotations

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for

from demo_data import QUIZ
from .db import db
from .security import current_user, current_profile, login_required
from .util import utcnow

bp = Blueprint("social", __name__)


# ---------------------------------------------------------------- quiz (resultado calculado no servidor)
@bp.get("/quiz")
def quiz():
    public_questions = [{"q": q["q"], "options": q["options"]} for q in QUIZ]  # sem o gabarito
    return render_template("quiz.html", questions=public_questions)


@bp.post("/quiz/resultado")
def quiz_result():
    payload = request.get_json(silent=True) or {}
    choices = payload.get("answers", [])
    if not isinstance(choices, list):
        return jsonify(ok=False, message="Respostas inválidas."), 400
    score = sum(1 for i, q in enumerate(QUIZ) if i < len(choices) and choices[i] == q["answer"])
    review = [{"question": q["q"], "chosen": (q["options"][choices[i]] if i < len(choices) and isinstance(choices[i], int) and 0 <= choices[i] < len(q["options"]) else None),
               "correct": q["options"][q["answer"]], "right": i < len(choices) and choices[i] == q["answer"]}
              for i, q in enumerate(QUIZ)]
    saved = False
    if current_user():
        with db() as conn:
            conn.execute("INSERT INTO quiz_results(user_id,score,total,created_at) VALUES(?,?,?,?)",
                         (session["user_id"], score, len(QUIZ), utcnow()))
        saved = True
    return jsonify(ok=True, score=score, total=len(QUIZ), saved=saved, review=review)


# ---------------------------------------------------------------- salas de conversa
def _get_room(slug):
    with db() as conn:
        room = conn.execute("SELECT * FROM rooms WHERE slug=?", (slug,)).fetchone()
        rooms = conn.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    if not room:
        abort(404)
    return room, rooms


def _serialize(row):
    return {"id": row["id"], "name": row["name"], "body": row["body"], "created_at": row["created_at"][:16].replace("T", " "),
            "initial": (row["name"][:1] or "?").upper()}


@bp.get("/sala")
@bp.get("/chat")
def room_redirect():
    return redirect(url_for("social.room_page", slug="geral"))


@bp.get("/sala/<slug>")
def room_page(slug):
    room, rooms = _get_room(slug)
    with db() as conn:
        rows = conn.execute("""SELECT m.id,m.body,m.created_at,u.name FROM chat_messages m JOIN users u ON u.id=m.user_id
                               WHERE m.room_id=? ORDER BY m.id DESC LIMIT 50""", (room["id"],)).fetchall()
        participants = conn.execute("""SELECT DISTINCT u.name FROM chat_messages m JOIN users u ON u.id=m.user_id
                                       WHERE m.room_id=? AND u.active=1 ORDER BY u.name LIMIT 20""", (room["id"],)).fetchall()
    messages = [_serialize(r) for r in reversed(rows)]
    return render_template("chat.html", room=room, rooms=rooms, messages=messages, participants=participants,
                           last_id=messages[-1]["id"] if messages else 0)


@bp.get("/sala/<slug>/mensagens")
def room_messages(slug):
    room, _ = _get_room(slug)
    after = request.args.get("after", 0, type=int)
    with db() as conn:
        rows = conn.execute("""SELECT m.id,m.body,m.created_at,u.name FROM chat_messages m JOIN users u ON u.id=m.user_id
                               WHERE m.room_id=? AND m.id>? ORDER BY m.id LIMIT 100""", (room["id"], after)).fetchall()
    return jsonify(ok=True, messages=[_serialize(r) for r in rows])


@bp.post("/sala/<slug>/mensagem")
@login_required
def chat_message(slug):
    room, _ = _get_room(slug)
    body = request.form.get("message", "").strip()
    wants_json = bool(request.headers.get("X-Requested-With"))
    profile = current_profile()
    if profile and profile["is_kid"]:
        msg = "O chat não está disponível em perfis infantis."
        if wants_json:
            return jsonify(ok=False, message=msg), 403
        flash(msg, "error")
        return redirect(url_for("social.room_page", slug=slug))
    if not body or len(body) > 500:
        if wants_json:
            return jsonify(ok=False, message="Escreva uma mensagem de até 500 caracteres."), 400
        flash("Escreva uma mensagem de até 500 caracteres.", "error")
        return redirect(url_for("social.room_page", slug=slug) + "#conversa")
    with db() as conn:
        cur = conn.execute("INSERT INTO chat_messages(user_id,body,created_at,room_id) VALUES(?,?,?,?)",
                           (session["user_id"], body, utcnow(), room["id"]))
        row = conn.execute("""SELECT m.id,m.body,m.created_at,u.name FROM chat_messages m JOIN users u ON u.id=m.user_id
                              WHERE m.id=?""", (cur.lastrowid,)).fetchone()
    if wants_json:
        return jsonify(ok=True, message=_serialize(row))
    return redirect(url_for("social.room_page", slug=slug) + "#conversa")


@bp.post("/sala/mensagem")
@login_required
def chat_message_legacy():
    return chat_message("geral")


@bp.get("/acessibilidade")
def accessibility():
    return render_template("accessibility.html")
