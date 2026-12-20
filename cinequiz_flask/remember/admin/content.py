"""Filmes, séries, temporadas, episódios e mídia (vídeos/legendas)."""
from __future__ import annotations

import sqlite3

from flask import abort, current_app, flash, redirect, render_template, request, url_for

from .. import catalog as cat
from ..config import (AGE_CHOICES, AUDIO_TYPES, GENRE_SUGGESTIONS, MOVIE_ID_OFFSET, PAGE_SIZE, QUALITY_NAMES,
                      SERIES_ID_OFFSET, VIDEO_FORMATS)
from ..db import db
from ..security import admin_required
from ..settings import log_action
from ..util import clean_url, remove_upload, save_subtitle, save_video, utcnow
from . import bp
from .forms import positive_int, read_episode_form, read_title_form

MOVIE_COLS = ("title,year,genre,age,rating,trailer,description,poster_url,banner_url,director,cast_list,duration,"
              "published,featured,available_from,available_until")
SERIES_COLS = ("title,year,genre,age,rating,trailer,description,poster_url,banner_url,director,cast_list,"
               "published,featured,available_from,available_until")


def _cid(kind, rid):
    return rid + (MOVIE_ID_OFFSET if kind == "movie" else SERIES_ID_OFFSET)


def purge_content(conn, cid):
    """Remove tudo que aponta para um título (listas, curtidas, histórico, notas, categorias, seções, banners)."""
    for table in ("my_list", "likes", "history", "playback_progress", "profile_ratings", "recommendations",
                  "content_categories", "home_section_items", "views"):
        conn.execute(f"DELETE FROM {table} WHERE content_id=?", (cid,))
    conn.execute("UPDATE banners SET content_id=NULL WHERE content_id=?", (cid,))


def _media_files(conn, kind, owner_id):
    return [r[0] for r in conn.execute("SELECT url FROM videos WHERE owner_kind=? AND owner_id=?", (kind, owner_id))] + \
           [r[0] for r in conn.execute("SELECT url FROM subtitles WHERE owner_kind=? AND owner_id=?", (kind, owner_id))]


def _discard_new(data, existing):
    for f in ("poster_url", "banner_url", "thumb_url"):
        if data.get(f) and data[f] != (existing or {}).get(f, ""):
            remove_upload(data[f])


def _form_ctx(kind, **extra):
    with db() as conn:
        cats = conn.execute("SELECT id,name FROM categories ORDER BY position,name").fetchall()
    return dict(kind=kind, genres=GENRE_SUGGESTIONS, ages=AGE_CHOICES, all_categories=cats, **extra)


def _save_categories(conn, cid, form):
    ids = {int(x) for x in form.getlist("categories") if x.isdigit()}
    conn.execute("DELETE FROM content_categories WHERE content_id=?", (cid,))
    for c in ids:
        if conn.execute("SELECT 1 FROM categories WHERE id=?", (c,)).fetchone():
            conn.execute("INSERT OR IGNORE INTO content_categories VALUES(?,?)", (cid, c))


# ------------------------------------------------------------------ lista
@bp.get("/conteudos")
@bp.get("/filmes")
@admin_required("content")
def contents():
    q, tipo, status = request.args.get("q", "").strip(), request.args.get("tipo", ""), request.args.get("status", "")
    items = cat.load_items(include_hidden=True)
    if q:
        items = cat.search_items(items, q)
    if tipo in {"movie", "series"}:
        items = [i for i in items if i["kind"] == tipo]
    if status == "published":
        items = [i for i in items if i["published"]]
    elif status == "draft":
        items = [i for i in items if not i["published"]]
    items = sorted(items, key=lambda i: i["created_at"], reverse=True) if not q else items
    pages = max(1, -(-len(items) // PAGE_SIZE))
    page = min(max(request.args.get("pagina", 1, type=int), 1), pages)
    return render_template("admin/contents.html", items=items[(page - 1) * PAGE_SIZE: page * PAGE_SIZE], total=len(items),
                           page=page, pages=pages, q=q, kind=tipo, status=status)


@bp.post("/conteudo/<kind>/<int:rid>/publicar")
@admin_required("content")
def toggle_publish(kind, rid):
    table = {"movie": "movies", "series": "series"}.get(kind) or abort(404)
    with db() as conn:
        row = conn.execute(f"SELECT published,title FROM {table} WHERE id=?", (rid,)).fetchone() or abort(404)
        conn.execute(f"UPDATE {table} SET published=? WHERE id=?", (0 if row["published"] else 1, rid))
    log_action("despublicar" if row["published"] else "publicar", f"{kind}:{rid}", row["title"])
    flash("Conteúdo despublicado (rascunho)." if row["published"] else "Conteúdo publicado no catálogo.", "success")
    nxt = request.form.get("next", "")
    return redirect(nxt if nxt.startswith("/admin/") and not nxt.startswith("//") else url_for("admin.contents"))


@bp.post("/conteudo/<kind>/<int:rid>/destaque")
@admin_required("content")
def toggle_feature(kind, rid):
    table = {"movie": "movies", "series": "series"}.get(kind) or abort(404)
    with db() as conn:
        row = conn.execute(f"SELECT featured,title FROM {table} WHERE id=?", (rid,)).fetchone() or abort(404)
        conn.execute(f"UPDATE {table} SET featured=? WHERE id=?", (0 if row["featured"] else 1, rid))
    log_action("remover destaque" if row["featured"] else "destacar", f"{kind}:{rid}", row["title"])
    flash("Removido dos destaques." if row["featured"] else "Título em destaque na página inicial.", "success")
    nxt = request.form.get("next", "")
    return redirect(nxt if nxt.startswith("/admin/") and not nxt.startswith("//") else url_for("admin.contents"))


# ------------------------------------------------------------------ filmes
@bp.route("/filmes/novo", methods=["GET", "POST"])
@admin_required("content")
def movie_new():
    if request.method == "POST":
        data, errors = read_title_form(request.form, request.files)
        if errors:
            _discard_new(data, {})
            return render_template("admin/title_form.html", form=request.form, errors=dict(errors), error_list=[m for _, m in errors],
                                   checked=set(request.form.getlist("categories")), **_form_ctx("movie")), 422
        with db() as conn:
            rid = conn.execute(f"INSERT INTO movies({MOVIE_COLS},created_at) VALUES({','.join(':' + c for c in MOVIE_COLS.split(','))},:created_at)",
                               {**data, "created_at": utcnow()}).lastrowid
            _save_categories(conn, _cid("movie", rid), request.form)
        log_action("criar filme", f"movie:{rid}", data["title"])
        flash("Filme cadastrado. Agora cadastre os vídeos e legendas." if data["published"] else "Filme salvo como rascunho. Cadastre os vídeos para publicar.", "success")
        return redirect(url_for("admin.movie_edit", rid=rid))
    return render_template("admin/title_form.html", form={"age": "Livre"}, errors={}, error_list=[], checked=set(), **_form_ctx("movie"))


@bp.route("/filmes/<int:rid>/editar", methods=["GET", "POST"])
@admin_required("content")
def movie_edit(rid):
    with db() as conn:
        row = conn.execute("SELECT * FROM movies WHERE id=?", (rid,)).fetchone() or abort(404)
        existing = dict(row)
        checked = {str(r[0]) for r in conn.execute("SELECT category_id FROM content_categories WHERE content_id=?", (_cid("movie", rid),))}
        videos, subs = cat.video_sources(conn, "movie", rid), cat.subtitle_tracks(conn, "movie", rid)
    media = dict(owner_kind="movie", owner_id=rid, videos=videos, subtitles=subs, qualities=QUALITY_NAMES, formats=VIDEO_FORMATS, audio_types=AUDIO_TYPES)
    if request.method == "POST":
        data, errors = read_title_form(request.form, request.files, existing)
        if errors:
            _discard_new(data, existing)
            return render_template("admin/title_form.html", form={**existing, **request.form}, errors=dict(errors), error_list=[m for _, m in errors],
                                   editing=True, item=existing, checked=set(request.form.getlist("categories")), media=media, **_form_ctx("movie")), 422
        with db() as conn:
            conn.execute(f"UPDATE movies SET {','.join(c + '=:' + c for c in MOVIE_COLS.split(','))} WHERE id=:id", {**data, "id": rid})
            _save_categories(conn, _cid("movie", rid), request.form)
        for f in ("poster_url", "banner_url"):
            if existing[f] and existing[f] != data[f]:
                remove_upload(existing[f])
        log_action("editar filme", f"movie:{rid}", data["title"])
        flash("Filme atualizado.", "success")
        return redirect(url_for("admin.movie_edit", rid=rid))
    return render_template("admin/title_form.html", form=existing, errors={}, error_list=[], editing=True, item=existing,
                           checked=checked, media=media, **_form_ctx("movie"))


@bp.post("/filmes/<int:rid>/excluir")
@admin_required("content")
def movie_delete(rid):
    with db() as conn:
        row = conn.execute("SELECT * FROM movies WHERE id=?", (rid,)).fetchone() or abort(404)
        files = [row["poster_url"], row["banner_url"]] + _media_files(conn, "movie", rid)
        conn.execute("DELETE FROM videos WHERE owner_kind='movie' AND owner_id=?", (rid,))
        conn.execute("DELETE FROM subtitles WHERE owner_kind='movie' AND owner_id=?", (rid,))
        purge_content(conn, _cid("movie", rid))
        conn.execute("DELETE FROM movies WHERE id=?", (rid,))
    for f in files:
        remove_upload(f)
    log_action("excluir filme", f"movie:{rid}", row["title"])
    flash("Filme removido do catálogo.", "success")
    return redirect(url_for("admin.contents"))


# ------------------------------------------------------------------ séries
@bp.get("/series")
@admin_required("content")
def series_list():
    return redirect(url_for("admin.contents", tipo="series"))


@bp.route("/series/novo", methods=["GET", "POST"])
@admin_required("content")
def series_new():
    if request.method == "POST":
        data, errors = read_title_form(request.form, request.files, is_series=True)
        if errors:
            _discard_new(data, {})
            return render_template("admin/title_form.html", form=request.form, errors=dict(errors), error_list=[m for _, m in errors],
                                   checked=set(request.form.getlist("categories")), **_form_ctx("series")), 422
        with db() as conn:
            rid = conn.execute(f"INSERT INTO series({SERIES_COLS},created_at) VALUES({','.join(':' + c for c in SERIES_COLS.split(','))},:created_at)",
                               {**data, "created_at": utcnow()}).lastrowid
            _save_categories(conn, _cid("series", rid), request.form)
        log_action("criar série", f"series:{rid}", data["title"])
        flash("Série cadastrada. Agora adicione as temporadas e os episódios.", "success")
        return redirect(url_for("admin.series_manage", sid=rid))
    return render_template("admin/title_form.html", form={"age": "Livre"}, errors={}, error_list=[], checked=set(), **_form_ctx("series"))


def _series_row(sid):
    with db() as conn:
        row = conn.execute("SELECT * FROM series WHERE id=?", (sid,)).fetchone()
    return dict(row) if row else abort(404)


@bp.route("/series/<int:sid>/editar", methods=["GET", "POST"])
@admin_required("content")
def series_edit(sid):
    existing = _series_row(sid)
    with db() as conn:
        checked = {str(r[0]) for r in conn.execute("SELECT category_id FROM content_categories WHERE content_id=?", (_cid("series", sid),))}
    if request.method == "POST":
        data, errors = read_title_form(request.form, request.files, existing, is_series=True)
        if errors:
            _discard_new(data, existing)
            return render_template("admin/title_form.html", form={**existing, **request.form}, errors=dict(errors), error_list=[m for _, m in errors],
                                   editing=True, item=existing, checked=set(request.form.getlist("categories")), **_form_ctx("series")), 422
        with db() as conn:
            conn.execute(f"UPDATE series SET {','.join(c + '=:' + c for c in SERIES_COLS.split(','))} WHERE id=:id", {**data, "id": sid})
            _save_categories(conn, _cid("series", sid), request.form)
        for f in ("poster_url", "banner_url"):
            if existing[f] and existing[f] != data[f]:
                remove_upload(existing[f])
        log_action("editar série", f"series:{sid}", data["title"])
        flash("Série atualizada.", "success")
        return redirect(url_for("admin.series_manage", sid=sid))
    return render_template("admin/title_form.html", form=existing, errors={}, error_list=[], editing=True, item=existing, checked=checked, **_form_ctx("series"))


@bp.post("/series/<int:sid>/excluir")
@admin_required("content")
def series_delete(sid):
    existing = _series_row(sid)
    with db() as conn:
        eps = conn.execute("SELECT e.id,e.thumb_url FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE s.series_id=?", (sid,)).fetchall()
        files = [existing["poster_url"], existing["banner_url"]] + [e["thumb_url"] for e in eps]
        for e in eps:
            files += _media_files(conn, "episode", e["id"])
            conn.execute("DELETE FROM videos WHERE owner_kind='episode' AND owner_id=?", (e["id"],))
            conn.execute("DELETE FROM subtitles WHERE owner_kind='episode' AND owner_id=?", (e["id"],))
        purge_content(conn, _cid("series", sid))
        conn.execute("DELETE FROM series WHERE id=?", (sid,))
    for f in files:
        remove_upload(f)
    log_action("excluir série", f"series:{sid}", existing["title"])
    flash("Série removida, com suas temporadas e episódios.", "success")
    return redirect(url_for("admin.contents"))


@bp.get("/series/<int:sid>")
@admin_required("content")
def series_manage(sid):
    item = _series_row(sid)
    with db() as conn:
        seasons = conn.execute("SELECT * FROM seasons WHERE series_id=? ORDER BY number", (sid,)).fetchall()
        episodes = conn.execute("SELECT e.* FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE s.series_id=? ORDER BY e.number", (sid,)).fetchall()
        counts = {e["id"]: conn.execute("SELECT COUNT(*) FROM videos WHERE owner_kind='episode' AND owner_id=?", (e["id"],)).fetchone()[0] for e in episodes}
    by_season = {s["id"]: [e for e in episodes if e["season_id"] == s["id"]] for s in seasons}
    return render_template("admin/series_manage.html", item=item, seasons=seasons, by_season=by_season, video_counts=counts)


@bp.post("/series/<int:sid>/temporadas")
@admin_required("content")
def season_add(sid):
    _series_row(sid)
    number, title = positive_int(request.form.get("number")), request.form.get("title", "").strip()[:80]
    if not number:
        flash("Informe o número da temporada (1 a 999).", "error")
    else:
        try:
            with db() as conn:
                conn.execute("INSERT INTO seasons(series_id,number,title) VALUES(?,?,?)", (sid, number, title))
            log_action("criar temporada", f"series:{sid}", f"T{number}")
            flash(f"Temporada {number} adicionada.", "success")
        except sqlite3.IntegrityError:
            flash(f"A temporada {number} já existe nesta série.", "error")
    return redirect(url_for("admin.series_manage", sid=sid))


def _season(season_id):
    with db() as conn:
        return conn.execute("SELECT * FROM seasons WHERE id=?", (season_id,)).fetchone() or abort(404)


@bp.post("/temporadas/<int:season_id>/editar")
@admin_required("content")
def season_edit(season_id):
    season = _season(season_id)
    number, title = positive_int(request.form.get("number")), request.form.get("title", "").strip()[:80]
    if not number:
        flash("Número de temporada inválido.", "error")
    else:
        try:
            with db() as conn:
                conn.execute("UPDATE seasons SET number=?, title=? WHERE id=?", (number, title, season_id))
            flash("Temporada atualizada.", "success")
        except sqlite3.IntegrityError:
            flash(f"A temporada {number} já existe nesta série.", "error")
    return redirect(url_for("admin.series_manage", sid=season["series_id"]))


@bp.post("/temporadas/<int:season_id>/publicar")
@admin_required("content")
def season_toggle(season_id):
    season = _season(season_id)
    with db() as conn:
        conn.execute("UPDATE seasons SET published=? WHERE id=?", (0 if season["published"] else 1, season_id))
    flash("Temporada despublicada." if season["published"] else "Temporada publicada.", "success")
    return redirect(url_for("admin.series_manage", sid=season["series_id"]))


@bp.post("/temporadas/<int:season_id>/excluir")
@admin_required("content")
def season_delete(season_id):
    season = _season(season_id)
    with db() as conn:
        eps = [r[0] for r in conn.execute("SELECT id FROM episodes WHERE season_id=?", (season_id,))]
        files = [r[0] for r in conn.execute("SELECT thumb_url FROM episodes WHERE season_id=?", (season_id,))]
        for e in eps:
            files += _media_files(conn, "episode", e)
            conn.execute("DELETE FROM videos WHERE owner_kind='episode' AND owner_id=?", (e,))
            conn.execute("DELETE FROM subtitles WHERE owner_kind='episode' AND owner_id=?", (e,))
            conn.execute("DELETE FROM playback_progress WHERE episode_id=?", (e,))
            conn.execute("UPDATE history SET episode_id=NULL WHERE episode_id=?", (e,))
        conn.execute("DELETE FROM seasons WHERE id=?", (season_id,))
    for f in files:
        remove_upload(f)
    log_action("excluir temporada", f"season:{season_id}")
    flash("Temporada removida, com seus episódios.", "success")
    return redirect(url_for("admin.series_manage", sid=season["series_id"]))


# ------------------------------------------------------------------ episódios
def _episode_ctx(row):
    with db() as conn:
        season = conn.execute("SELECT * FROM seasons WHERE id=?", (row["season_id"],)).fetchone()
        videos, subs = cat.video_sources(conn, "episode", row["id"]), cat.subtitle_tracks(conn, "episode", row["id"])
    media = dict(owner_kind="episode", owner_id=row["id"], videos=videos, subtitles=subs, qualities=QUALITY_NAMES, formats=VIDEO_FORMATS, audio_types=AUDIO_TYPES)
    return season, media


@bp.route("/temporadas/<int:season_id>/episodios/novo", methods=["GET", "POST"])
@admin_required("content")
def episode_new(season_id):
    season = _season(season_id)
    item = _series_row(season["series_id"])
    if request.method == "POST":
        data, errors = read_episode_form(request.form, request.files)
        if not errors:
            try:
                with db() as conn:
                    eid = conn.execute("""INSERT INTO episodes(season_id,number,title,description,duration,thumb_url,published,intro_start,intro_end)
                                          VALUES(?,?,?,?,?,?,?,?,?)""", (season_id, data["number"], data["title"], data["description"], data["duration"],
                                                                      data["thumb_url"], data["published"], data["intro_start"], data["intro_end"])).lastrowid
                log_action("criar episódio", f"episode:{eid}", data["title"])
                flash("Episódio criado. Cadastre agora o vídeo e as legendas.", "success")
                return redirect(url_for("admin.episode_edit", eid=eid))
            except sqlite3.IntegrityError:
                errors.append(("number", f"O episódio {data['number']} já existe nesta temporada."))
        _discard_new(data, {})
        return render_template("admin/episode_form.html", item=item, season=season, form=request.form, errors=dict(errors), error_list=[m for _, m in errors]), 422
    with db() as conn:
        last = conn.execute("SELECT COALESCE(MAX(number),0) FROM episodes WHERE season_id=?", (season_id,)).fetchone()[0]
    return render_template("admin/episode_form.html", item=item, season=season, form={"number": last + 1, "published": "1"}, errors={}, error_list=[])


@bp.route("/episodios/<int:eid>/editar", methods=["GET", "POST"])
@admin_required("content")
def episode_edit(eid):
    with db() as conn:
        row = conn.execute("SELECT * FROM episodes WHERE id=?", (eid,)).fetchone() or abort(404)
    existing = dict(row)
    season, media = _episode_ctx(row)
    item = _series_row(season["series_id"])
    if request.method == "POST":
        data, errors = read_episode_form(request.form, request.files, existing)
        if not errors:
            try:
                with db() as conn:
                    conn.execute("""UPDATE episodes SET number=?,title=?,description=?,duration=?,thumb_url=?,published=?,intro_start=?,intro_end=? WHERE id=?""",
                                 (data["number"], data["title"], data["description"], data["duration"], data["thumb_url"], data["published"],
                                  data["intro_start"], data["intro_end"], eid))
                if existing["thumb_url"] != data["thumb_url"]:
                    remove_upload(existing["thumb_url"])
                log_action("editar episódio", f"episode:{eid}", data["title"])
                flash("Episódio atualizado.", "success")
                return redirect(url_for("admin.episode_edit", eid=eid))
            except sqlite3.IntegrityError:
                errors.append(("number", f"O episódio {data['number']} já existe nesta temporada."))
        _discard_new(data, existing)
        return render_template("admin/episode_form.html", item=item, season=season, form={**existing, **request.form}, errors=dict(errors),
                               error_list=[m for _, m in errors], editing=True, episode=existing, media=media), 422
    return render_template("admin/episode_form.html", item=item, season=season, form={**existing, "published": "1" if existing["published"] else ""},
                           errors={}, error_list=[], editing=True, episode=existing, media=media)


@bp.post("/episodios/<int:eid>/publicar")
@admin_required("content")
def episode_toggle(eid):
    with db() as conn:
        row = conn.execute("SELECT e.published, s.series_id FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE e.id=?", (eid,)).fetchone() or abort(404)
        conn.execute("UPDATE episodes SET published=? WHERE id=?", (0 if row["published"] else 1, eid))
    flash("Episódio despublicado." if row["published"] else "Episódio publicado.", "success")
    return redirect(url_for("admin.series_manage", sid=row["series_id"]))


@bp.post("/episodios/<int:eid>/mover/<direction>")
@admin_required("content")
def episode_move(eid, direction):
    if direction not in {"acima", "abaixo"}:
        abort(404)
    with db() as conn:
        row = conn.execute("SELECT e.*, s.series_id FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE e.id=?", (eid,)).fetchone() or abort(404)
        op, order = ("<", "DESC") if direction == "acima" else (">", "ASC")
        other = conn.execute(f"SELECT id,number FROM episodes WHERE season_id=? AND number{op}? ORDER BY number {order} LIMIT 1", (row["season_id"], row["number"])).fetchone()
        if other:   # troca os números (via valor temporário por causa da restrição UNIQUE)
            conn.execute("UPDATE episodes SET number=-1 WHERE id=?", (eid,))
            conn.execute("UPDATE episodes SET number=? WHERE id=?", (row["number"], other["id"]))
            conn.execute("UPDATE episodes SET number=? WHERE id=?", (other["number"], eid))
    return redirect(url_for("admin.series_manage", sid=row["series_id"]))


@bp.post("/episodios/<int:eid>/excluir")
@admin_required("content")
def episode_delete(eid):
    with db() as conn:
        row = conn.execute("SELECT e.thumb_url, s.series_id FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE e.id=?", (eid,)).fetchone() or abort(404)
        files = [row["thumb_url"]] + _media_files(conn, "episode", eid)
        conn.execute("DELETE FROM videos WHERE owner_kind='episode' AND owner_id=?", (eid,))
        conn.execute("DELETE FROM subtitles WHERE owner_kind='episode' AND owner_id=?", (eid,))
        conn.execute("DELETE FROM playback_progress WHERE episode_id=?", (eid,))
        conn.execute("UPDATE history SET episode_id=NULL WHERE episode_id=?", (eid,))
        conn.execute("DELETE FROM episodes WHERE id=?", (eid,))
    for f in files:
        remove_upload(f)
    log_action("excluir episódio", f"episode:{eid}")
    flash("Episódio removido.", "success")
    return redirect(url_for("admin.series_manage", sid=row["series_id"]))


# ------------------------------------------------------------------ mídia: vídeos e legendas
def _owner_back(kind, owner_id):
    with db() as conn:
        table = "movies" if kind == "movie" else "episodes"
        if not conn.execute(f"SELECT 1 FROM {table} WHERE id=?", (owner_id,)).fetchone():
            abort(404)
    return url_for("admin.movie_edit", rid=owner_id) if kind == "movie" else url_for("admin.episode_edit", eid=owner_id)


@bp.post("/midia/<owner_kind>/<int:owner_id>/video")
@admin_required("content")
def video_add(owner_kind, owner_id):
    if owner_kind not in {"movie", "episode"}:
        abort(404)
    back = _owner_back(owner_kind, owner_id)
    form = request.form
    quality, fmt = form.get("quality", "original"), form.get("format", "mp4")
    audio_type, lang = form.get("audio_type", "original"), (form.get("audio_lang", "pt-BR").strip() or "pt-BR")[:12]
    codec = form.get("codec", "").strip()[:30]
    errors = []
    if quality not in QUALITY_NAMES:
        errors.append("Qualidade inválida.")
    if fmt not in VIDEO_FORMATS:
        errors.append("Formato inválido.")
    if audio_type not in AUDIO_TYPES:
        errors.append("Tipo de áudio inválido.")
    url, _ok = clean_url(form.get("url"))
    if form.get("url", "").strip() and not url:
        errors.append("URL de reprodução: informe um endereço http(s) válido.")
    upload = request.files.get("file")
    saved = ""
    if not errors:
        if upload and upload.filename:
            saved, kind, problem = save_video(upload)
            if problem:
                errors.append(problem)
            else:
                url, fmt = saved, kind
        elif not url:
            errors.append("Envie um arquivo de vídeo ou informe a URL de reprodução autorizada.")
        elif fmt == "hls" and ".m3u8" not in url.lower():
            errors.append("Para HLS, a URL deve apontar para um arquivo .m3u8.")
        elif fmt != "hls" and ".m3u8" in url.lower():
            errors.append("Essa URL é uma lista HLS (.m3u8): escolha o formato HLS.")
    with db() as conn:
        if not errors and conn.execute("SELECT 1 FROM videos WHERE owner_kind=? AND owner_id=? AND quality=? AND audio_lang=? AND audio_type=?",
                                       (owner_kind, owner_id, quality, lang, audio_type)).fetchone():
            errors.append(f"Já existe um vídeo {quality} com áudio {lang} ({audio_type}). Exclua-o antes de cadastrar outro.")
        if not errors:
            conn.execute("INSERT INTO videos(owner_kind,owner_id,url,quality,format,codec,audio_lang,audio_type,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                         (owner_kind, owner_id, url, quality, fmt, codec, lang, audio_type, utcnow()))
    if errors:
        remove_upload(saved)
        for e in errors:
            flash(e, "error")
    else:
        log_action("adicionar vídeo", f"{owner_kind}:{owner_id}", f"{quality} {fmt} {lang}")
        flash(f"Vídeo {quality} ({fmt}) cadastrado.", "success")
    return redirect(back + "#midia")


@bp.post("/midia/video/<int:vid>/excluir")
@admin_required("content")
def video_delete(vid):
    with db() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone() or abort(404)
        conn.execute("DELETE FROM videos WHERE id=?", (vid,))
    remove_upload(row["url"])
    log_action("remover vídeo", f"{row['owner_kind']}:{row['owner_id']}", row["quality"])
    flash("Vídeo removido.", "success")
    return redirect(_owner_back(row["owner_kind"], row["owner_id"]) + "#midia")


@bp.post("/midia/<owner_kind>/<int:owner_id>/legenda")
@admin_required("content")
def subtitle_add(owner_kind, owner_id):
    if owner_kind not in {"movie", "episode"}:
        abort(404)
    back = _owner_back(owner_kind, owner_id)
    lang, label = (request.form.get("lang", "pt-BR").strip() or "pt-BR")[:12], request.form.get("label", "").strip()[:60]
    url, problem = save_subtitle(request.files.get("file"))
    if not url and not problem:
        url, ok = clean_url(request.form.get("url"))
        if not url:
            problem = "Envie um arquivo .vtt/.srt ou informe o endereço http(s) da legenda."
    if problem:
        flash(problem, "error")
    else:
        with db() as conn:
            conn.execute("INSERT INTO subtitles(owner_kind,owner_id,lang,label,url,created_at) VALUES(?,?,?,?,?,?)",
                         (owner_kind, owner_id, lang, label or lang, url, utcnow()))
        log_action("adicionar legenda", f"{owner_kind}:{owner_id}", lang)
        flash("Legenda cadastrada.", "success")
    return redirect(back + "#midia")


@bp.post("/midia/legenda/<int:sid>/excluir")
@admin_required("content")
def subtitle_delete(sid):
    with db() as conn:
        row = conn.execute("SELECT * FROM subtitles WHERE id=?", (sid,)).fetchone() or abort(404)
        conn.execute("DELETE FROM subtitles WHERE id=?", (sid,))
    remove_upload(row["url"])
    flash("Legenda removida.", "success")
    return redirect(_owner_back(row["owner_kind"], row["owner_id"]) + "#midia")
