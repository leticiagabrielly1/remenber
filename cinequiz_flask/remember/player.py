"""Player: página de reprodução, progresso, visualizações e entrega de mídia local."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import Blueprint, abort, current_app, jsonify, render_template, request, send_from_directory, session, url_for

from . import catalog as cat
from .db import db
from .security import admin_role, current_profile, profile_required
from .util import utcnow

bp = Blueprint("player", __name__)


def _config(conn, item, kind, owner_id, episode=None, ep_list=None, profile=None):
    sources = cat.video_sources(conn, kind, owner_id)
    tracks = cat.subtitle_tracks(conn, kind, owner_id)
    cid, eid = item["id"], (episode["id"] if episode else 0)
    resume = 0
    row = conn.execute("SELECT * FROM playback_progress WHERE profile_id=? AND content_id=? AND episode_id=?", (profile["id"], cid, eid)).fetchone()
    if row and not row["completed"] and row["position"] > 5:
        resume = row["position"]
    nxt = prev = None
    if episode and ep_list:
        i = next(idx for idx, e in enumerate(ep_list) if e["id"] == episode["id"])
        mk = lambda e: {"url": url_for("player.watch_episode", sid=item["db_id"], eid=e["id"]), "title": e["title"],
                        "label": f"T{e['season_number']}:E{e['number']}", "playable": cat.has_video(conn, "episode", e["id"])}
        nxt = mk(ep_list[i + 1]) if i + 1 < len(ep_list) else None
        prev = mk(ep_list[i - 1]) if i > 0 else None
    return {
        "contentId": cid, "episodeId": eid, "title": item["title"],
        "subtitle": f"T{episode['season_number']}:E{episode['number']} · {episode['title']}" if episode else "",
        "sources": [{k: s[k] for k in ("id", "url", "quality", "label", "format", "codec", "audio_lang", "audio_type")} for s in sources],
        "tracks": [{"lang": t["lang"], "label": t["label"] or t["lang"], "url": t["url"]} for t in tracks],
        "resume": resume, "next": nxt, "prev": prev,
        "intro": [episode["intro_start"], episode["intro_end"]] if episode and episode["intro_end"] > episode["intro_start"] else None,
        "poster": item["banner"], "backUrl": item["url"],
        "progressUrl": url_for("player.save_progress"), "viewUrl": url_for("player.register_view"),
        "hlsScript": url_for("static", filename="js/vendor/hls.min.js"),
    }


@bp.get("/assistir/filme/<int:cid>")
@profile_required
def watch_movie(cid):
    profile = current_profile()
    item = cat.find_item(cid, include_hidden=bool(admin_role()), kids=bool(profile["is_kid"]))
    if not item or item["kind"] != "movie":
        abort(404)
    with db() as conn:
        config = _config(conn, item, "movie", item["db_id"], profile=profile)
    return render_template("watch.html", item=item, config=config, episode=None)


@bp.get("/assistir/serie/<int:sid>/episodio/<int:eid>")
@profile_required
def watch_episode(sid, eid):
    profile = current_profile()
    hidden_ok = bool(admin_role())
    item = cat.find_item(sid + 20000, include_hidden=hidden_ok, kids=bool(profile["is_kid"]))
    if not item or item["kind"] != "series":
        abort(404)
    with db() as conn:
        eps = cat.series_episodes(conn, sid, include_hidden=hidden_ok)
        episode = next((e for e in eps if e["id"] == eid), None)
        if not episode:
            abort(404)
        config = _config(conn, item, "episode", eid, episode, eps, profile)
    return render_template("watch.html", item=item, config=config, episode=episode)


def _profile_content(conn, profile):
    cid, eid = request.form.get("content_id", type=int), request.form.get("episode_id", 0, type=int) or 0
    if not cid:
        return None, None, None
    kind, db_id = cat.split_cid(cid)
    if kind == "movie" and conn.execute("SELECT 1 FROM movies WHERE id=?", (db_id,)).fetchone() and eid == 0:
        return cid, 0, conn.execute("SELECT genre FROM movies WHERE id=?", (db_id,)).fetchone()[0]
    if kind == "series" and eid and conn.execute(
            "SELECT 1 FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE e.id=? AND s.series_id=?", (eid, db_id)).fetchone():
        return cid, eid, conn.execute("SELECT genre FROM series WHERE id=?", (db_id,)).fetchone()[0]
    return None, None, None


@bp.post("/api/progresso")
@profile_required
def save_progress():
    profile = current_profile()
    position = max(0.0, request.form.get("position", 0, type=float) or 0.0)
    duration = max(0.0, request.form.get("duration", 0, type=float) or 0.0)
    with db() as conn:
        cid, eid, _ = _profile_content(conn, profile)
        if cid is None:
            return jsonify(ok=False, message="Conteúdo inválido."), 400
        completed = 1 if duration > 0 and (position / duration >= 0.95 or duration - position <= 15) else 0
        now = utcnow()
        conn.execute("""INSERT INTO playback_progress(profile_id,content_id,episode_id,position,duration,completed,updated_at) VALUES(?,?,?,?,?,?,?)
                        ON CONFLICT(profile_id,content_id,episode_id) DO UPDATE SET position=excluded.position,
                        duration=excluded.duration, completed=excluded.completed, updated_at=excluded.updated_at""",
                     (profile["id"], cid, eid, position, duration, completed, now))
        conn.execute("INSERT OR REPLACE INTO history(profile_id,content_id,episode_id,watched_at) VALUES(?,?,?,?)",
                     (profile["id"], cid, eid or None, now))
    return jsonify(ok=True, completed=bool(completed))


@bp.post("/api/visualizacao")
@profile_required
def register_view():
    profile = current_profile()
    with db() as conn:
        cid, eid, genre = _profile_content(conn, profile)
        if cid is None:
            return jsonify(ok=False, message="Conteúdo inválido."), 400
        recent = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        dup = conn.execute("SELECT 1 FROM views WHERE profile_id=? AND content_id=? AND episode_id=? AND viewed_at>?",
                           (profile["id"], cid, eid, recent)).fetchone()
        if not dup:
            conn.execute("INSERT INTO views(profile_id,content_id,episode_id,genre,viewed_at) VALUES(?,?,?,?,?)",
                         (profile["id"], cid, eid, genre, utcnow()))
        conn.execute("INSERT OR REPLACE INTO history(profile_id,content_id,episode_id,watched_at) VALUES(?,?,?,?)",
                     (profile["id"], cid, eid or None, utcnow()))
    return jsonify(ok=True, counted=not dup)


MIME = {".m3u8": "application/vnd.apple.mpegurl", ".ts": "video/mp2t", ".vtt": "text/vtt; charset=utf-8",
        ".mp4": "video/mp4", ".webm": "video/webm", ".m4s": "video/iso.segment"}


@bp.get("/midia/<path:filename>")
def media(filename):
    """Entrega arquivos de vídeo/legenda locais com suporte a Range (avançar/retroceder no player)."""
    from pathlib import Path
    ext = Path(filename).suffix.lower()
    if ext not in MIME:
        abort(404)
    resp = send_from_directory(current_app.config["MEDIA_DIR"], filename, conditional=True, max_age=0)
    resp.headers["Content-Type"] = MIME[ext]
    resp.headers["Accept-Ranges"] = "bytes"
    return resp
