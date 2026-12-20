"""Minha lista, curtidos, avaliações e histórico (sempre por perfil)."""
from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from . import catalog as cat
from .db import db
from .security import current_profile, profile_required
from .util import utcnow

bp = Blueprint("library", __name__)


def _item_or_404(cid, profile):
    item = cat.find_item(cid, kids=bool(profile["is_kid"]))
    if not item:
        return None
    return item


def _toggle(table, col_time):
    profile = current_profile()
    cid = request.view_args["cid"]
    if not _item_or_404(cid, profile):
        return jsonify(ok=False, message="Título não encontrado."), 404
    with db() as conn:
        exists = conn.execute(f"SELECT 1 FROM {table} WHERE profile_id=? AND content_id=?", (profile["id"], cid)).fetchone()
        if exists:
            conn.execute(f"DELETE FROM {table} WHERE profile_id=? AND content_id=?", (profile["id"], cid))
        else:
            conn.execute(f"INSERT INTO {table}(profile_id,content_id,{col_time}) VALUES(?,?,?)", (profile["id"], cid, utcnow()))
        count = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE content_id=?", (cid,)).fetchone()[0]
    return jsonify(ok=True, active=not exists, count=count)


@bp.post("/lista/<int:cid>")
@bp.post("/favorito/<int:cid>")        # rota antiga mantida
@profile_required
def toggle_list(cid):
    return _toggle("my_list", "added_at")


@bp.post("/curtir/<int:cid>")
@profile_required
def toggle_like(cid):
    return _toggle("likes", "created_at")


@bp.post("/avaliar/<int:cid>")
@profile_required
def rate(cid):
    profile = current_profile()
    if not _item_or_404(cid, profile):
        return jsonify(ok=False, message="Título não encontrado."), 404
    value = request.form.get("rating", type=int)
    if value is None or not 0 <= value <= 10:
        return jsonify(ok=False, message="Escolha uma nota entre 0 e 10."), 400
    with db() as conn:
        conn.execute("""INSERT INTO profile_ratings(profile_id,content_id,value,updated_at) VALUES(?,?,?,?)
                        ON CONFLICT(profile_id,content_id) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at""",
                     (profile["id"], cid, value, utcnow()))
        average, n = conn.execute("SELECT AVG(value),COUNT(*) FROM profile_ratings WHERE content_id=?", (cid,)).fetchone()
    return jsonify(ok=True, rating=round(average or 0, 1), count=n, message="Sua avaliação foi salva.")


def _library_page(table, title, empty_title, empty_text, order="added_at"):
    profile = current_profile()
    with db() as conn:
        ids = [r[0] for r in conn.execute(f"SELECT content_id FROM {table} WHERE profile_id=? ORDER BY {order} DESC", (profile["id"],))]
        state = cat.profile_state(conn, profile["id"])
    by_id = cat.items_by_id(cat.load_items(kids=bool(profile["is_kid"])))
    items = [by_id[i] for i in ids if i in by_id]
    tipo = request.args.get("tipo", "")
    if tipo in {"filme", "serie"}:
        items = [i for i in items if (i["kind"] == "movie") == (tipo == "filme")]
    genre = request.args.get("genero", "")
    genres = sorted({by_id[i]["genre"] for i in ids if i in by_id})
    if genre:
        items = [i for i in items if i["genre"] == genre]
    return render_template("library/list.html", items=items, title=title, empty_title=empty_title, empty_text=empty_text, state=state,
                           genres=genres, tipo=tipo, genre=genre)


@bp.get("/minha-lista")
@bp.get("/meus-favoritos")
@profile_required
def my_list():
    return _library_page("my_list", "Minha lista", "Sua lista está vazia", "Use o botão + nos títulos para guardá-los aqui.")


@bp.get("/curtidos")
@profile_required
def liked():
    return _library_page("likes", "Títulos curtidos", "Nenhum título curtido", "Use o botão de curtir para marcar o que você gostou.", "created_at")


@bp.get("/historico")
@profile_required
def history():
    profile = current_profile()
    with db() as conn:
        rows = conn.execute("""SELECT h.content_id, h.episode_id, h.watched_at, p.position, p.duration, p.completed FROM history h
                               LEFT JOIN playback_progress p ON p.profile_id=h.profile_id AND p.content_id=h.content_id AND p.episode_id=COALESCE(h.episode_id,0)
                               WHERE h.profile_id=? ORDER BY h.watched_at DESC""", (profile["id"],)).fetchall()
        state = cat.profile_state(conn, profile["id"])
        by_id = cat.items_by_id(cat.load_items(kids=bool(profile["is_kid"])))
        entries = []
        for r in rows:
            item = by_id.get(r["content_id"])
            if not item:
                continue
            ep_label = ""
            watch_url = item["url"]
            if item["kind"] == "series" and r["episode_id"]:
                ep = conn.execute("SELECT e.id,e.number,e.title,s.number AS sn FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE e.id=?", (r["episode_id"],)).fetchone()
                if ep:
                    ep_label = f"T{ep['sn']}:E{ep['number']} · {ep['title']}"
                    watch_url = url_for("player.watch_episode", sid=item["db_id"], eid=ep["id"])
            elif item["kind"] == "movie":
                watch_url = url_for("player.watch_movie", cid=item["id"])
            pct = 100 if r["completed"] else int(r["position"] / r["duration"] * 100) if r["duration"] and r["position"] else 0
            entries.append({"item": item, "when": r["watched_at"], "ep_label": ep_label, "pct": pct, "watch_url": watch_url})
    return render_template("library/history.html", entries=entries, state=state)


@bp.post("/historico/<int:cid>/remover")
@profile_required
def history_remove(cid):
    profile = current_profile()
    with db() as conn:
        conn.execute("DELETE FROM history WHERE profile_id=? AND content_id=?", (profile["id"], cid))
        conn.execute("DELETE FROM playback_progress WHERE profile_id=? AND content_id=?", (profile["id"], cid))
    flash("Título removido do histórico.", "success")
    return redirect(url_for("library.history"))


@bp.post("/historico/limpar")
@profile_required
def history_clear():
    profile = current_profile()
    with db() as conn:
        conn.execute("DELETE FROM history WHERE profile_id=?", (profile["id"],))
        conn.execute("DELETE FROM playback_progress WHERE profile_id=?", (profile["id"],))
        conn.execute("DELETE FROM recommendations WHERE profile_id=?", (profile["id"],))
    flash("Histórico limpo.", "success")
    return redirect(url_for("library.history"))
