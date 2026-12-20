"""Página inicial, catálogo, busca e páginas de detalhes."""
from __future__ import annotations

from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for

from . import catalog as cat
from .config import GENRE_SUGGESTIONS
from .db import db
from .security import admin_role, current_profile, current_user
from .settings import get_setting

bp = Blueprint("browse", __name__)
GRID_PAGE = 36
EMPTY_STATE = {"list": set(), "likes": set(), "ratings": {}}


def viewer():
    """(perfil, é_infantil, estado do perfil). Sem login/perfil: catálogo público sem dados pessoais."""
    profile = current_profile() if current_user() else None
    state = EMPTY_STATE
    if profile:
        with db() as conn:
            state = cat.profile_state(conn, profile["id"])
    return profile, bool(profile and profile["is_kid"]), state


def _hero_from_item(it, has_video):
    return {"title": it["title"], "kicker": it["type_label"].upper() + " EM DESTAQUE", "description": it["description"],
            "image": it["banner"], "url": it["url"], "cid": it["id"], "year": it["year"], "genre": it["genre"], "age": it["age"],
            "rating": it["rating"], "trailer": it["trailer"], "hue": it["hue"],
            "play_url": (url_for("player.watch_movie", cid=it["id"]) if it["kind"] == "movie" else url_for("browse.series_detail", sid=it["db_id"], assistir=1)) if has_video else "",
            "duration": it["duration"]}


def build_hero(conn, items, by_id):
    slides = []
    for b in conn.execute("SELECT * FROM banners WHERE kind='hero' AND active=1 ORDER BY position, id"):
        target = by_id.get(b["content_id"]) if b["content_id"] else None
        slide = _hero_from_item(target, True) if target else {"description": "", "year": "", "genre": "", "age": "", "rating": "", "cid": 0,
                                                              "trailer": "", "url": b["link_url"] or "#", "play_url": "", "duration": "", "kicker": "NOVIDADE", "hue": 215}
        slide.update(title=b["title"], image=b["image_url"] or slide.get("image", ""))
        if b["subtitle"]:
            slide["description"] = b["subtitle"]
        slides.append(slide)
    featured = [i for i in items if i["featured"]][:5]
    for it in featured:
        owner = "movie" if it["kind"] == "movie" else None
        has = cat.has_video(conn, "movie", it["db_id"]) if owner else True
        slides.append(_hero_from_item(it, has))
    if not slides:
        for it in sorted(items, key=lambda i: -i["rating"])[:4]:
            slides.append(_hero_from_item(it, False))
    return slides[:8]


def build_rows(conn, items, profile, state):
    by_id = cat.items_by_id(items)
    rows = []
    for s in conn.execute("SELECT * FROM home_sections WHERE visible=1 ORDER BY position, id").fetchall():
        k, limit, found, extra = s["kind"], s["item_limit"] or 14, [], {}
        if k == "continue":
            found = cat.continue_watching(conn, profile["id"], by_id, limit) if profile else []
            extra["continue"] = True
        elif k == "recommended":
            found = cat.recommend(conn, profile["id"], items, limit) if profile else []
        elif k == "my_list":
            ids = [r[0] for r in conn.execute("SELECT content_id FROM my_list WHERE profile_id=? ORDER BY added_at DESC", (profile["id"],))] if profile else []
            found = [by_id[i] for i in ids if i in by_id]
        elif k == "releases":
            found = sorted(items, key=lambda i: (int(i["year"] or 0), i["created_at"]), reverse=True)
        elif k == "new":
            found = sorted(items, key=lambda i: i["created_at"], reverse=True)
        elif k == "popular_movies":
            found = sorted([i for i in items if i["kind"] == "movie"], key=lambda i: (-i["popularity"], -i["rating"]))
        elif k == "popular_series":
            found = sorted([i for i in items if i["kind"] == "series"], key=lambda i: (-i["popularity"], -i["rating"]))
        elif k == "most_watched":
            found = sorted([i for i in items if i["views"] > 0], key=lambda i: -i["views"])
        elif k == "category":
            ids = {r[0] for r in conn.execute("SELECT content_id FROM content_categories WHERE category_id=?", (s["source"],))}
            found = [i for i in items if i["id"] in ids]
        elif k == "manual":
            found = [by_id[r[0]] for r in conn.execute("SELECT content_id FROM home_section_items WHERE section_id=? ORDER BY position", (s["id"],)) if r[0] in by_id]
        if found:
            rows.append({"id": s["id"], "title": s["title"], "items": found[:limit], **extra})
    return rows


@bp.get("/")
def home():
    if request.args.get("modal"):                      # links antigos (?modal=login)
        return redirect(url_for("auth.register") if request.args["modal"] == "register" else url_for("auth.login_page"))
    profile, kids, state = viewer()
    items = cat.load_items(kids=kids)
    with db() as conn:
        by_id = cat.items_by_id(items)
        slides = build_hero(conn, items, by_id)
        for s in slides:
            s["in_list"] = s.get("cid") in state["list"]
        rows = build_rows(conn, items, profile, state)
        promos = [dict(b) for b in conn.execute("SELECT * FROM banners WHERE kind='promo' AND active=1 ORDER BY position, id")]
    return render_template("home.html", slides=slides, rows=rows, promos=promos, state=state, profile=profile, anonymous=not profile)


def _listing(page_title, forced_type=None, category=None):
    profile, kids, state = viewer()
    items = cat.load_items(kids=kids)
    args = request.args
    if forced_type:
        items = [i for i in items if (i["kind"] == "movie" if forced_type == "filme" else i["ctype"] == forced_type)]
    if category is not None:
        with db() as conn:
            ids = {r[0] for r in conn.execute("SELECT content_id FROM content_categories WHERE category_id=?", (category["id"],))}
        items = [i for i in items if i["id"] in ids]
    all_genres = sorted({i["genre"] for i in items})
    results = cat.apply_filters(items, args)
    page = max(1, args.get("pagina", 1, type=int))
    pages = max(1, -(-len(results) // GRID_PAGE))
    page = min(page, pages)
    query = {k: v for k, v in args.items() if k != "pagina" and v}
    return render_template("browse.html", items=results[(page - 1) * GRID_PAGE: page * GRID_PAGE], total=len(results), genres=all_genres,
                           page_title=page_title, args=args, page=page, pages=pages, query=query, state=state,
                           years=sorted({i["year"] for i in items}, reverse=True), forced_type=forced_type)


@bp.get("/catalogo")
def catalog_page():
    return _listing("Catálogo completo")


@bp.get("/busca")
def search_page():
    return _listing("Resultados da busca")


@bp.get("/filmes")
def movies_page():
    return _listing("Filmes", forced_type="filme")


@bp.get("/series")
def series_list():
    return _listing("Séries", forced_type="serie")


@bp.get("/animacoes")
def animations_page():
    return _listing("Animações", forced_type="animacao")


@bp.get("/documentarios")
def documentaries_page():
    return _listing("Documentários", forced_type="documentario")


@bp.get("/categoria/<slug>")
def category_page(slug):
    with db() as conn:
        category = conn.execute("SELECT * FROM categories WHERE slug=? AND visible=1", (slug,)).fetchone()
    if not category:
        abort(404)
    return _listing(category["name"], category=category)


@bp.get("/api/busca")
def search_api():
    _, kids, _ = viewer()
    results = cat.search_items(cat.load_items(kids=kids), request.args.get("q", ""))[:8]
    return jsonify(ok=True, results=[{"title": i["title"], "url": i["url"], "year": i["year"], "type": i["type_label"], "cover": i["cover"]} for i in results])


def _visible(cid):
    profile, kids, state = viewer()
    hidden_ok = bool(admin_role())            # administradores podem pré-visualizar rascunhos
    return profile, kids, state, cat.find_item(cid, include_hidden=hidden_ok, kids=kids), hidden_ok


@bp.get("/filme/<int:cid>")
def movie_detail(cid):
    profile, kids, state, item, hidden_ok = _visible(cid)
    if not item or item["kind"] != "movie":
        abort(404)
    with db() as conn:
        playable = cat.has_video(conn, "movie", item["db_id"])
        categories = [r[0] for r in conn.execute(
            "SELECT c.name FROM categories c JOIN content_categories cc ON cc.category_id=c.id WHERE cc.content_id=? AND c.visible=1", (cid,))]
        resume = None
        if profile:
            r = conn.execute("SELECT * FROM playback_progress WHERE profile_id=? AND content_id=? AND episode_id=0", (profile["id"], cid)).fetchone()
            if r and not r["completed"] and r["position"] > 5:
                resume = {"position": r["position"], "pct": int(r["position"] / r["duration"] * 100) if r["duration"] else 0}
    similar = cat.similar_items(item, cat.load_items(kids=kids))
    return render_template("title.html", item=item, similar=similar, state=state, playable=playable, categories=categories,
                           resume=resume, my_rating=state["ratings"].get(cid), preview=not item["available"])


@bp.get("/serie/<int:sid>")
def series_detail(sid):
    profile, kids, state, item, hidden_ok = _visible(sid + 20000)
    if not item or item["kind"] != "series":
        abort(404)
    with db() as conn:
        eps = cat.series_episodes(conn, sid, include_hidden=hidden_ok)
        seasons = sorted({(e["season_number"], e["season_title"]) for e in eps})
        selected = request.args.get("temporada", type=int)
        current_season = selected if selected in {s[0] for s in seasons} else (seasons[0][0] if seasons else None)
        progress = {}
        if profile:
            progress = {r["episode_id"]: r for r in conn.execute("SELECT * FROM playback_progress WHERE profile_id=? AND content_id=?", (profile["id"], item["id"]))}
        for e in eps:
            e["has_video"] = cat.has_video(conn, "episode", e["id"])
            p = progress.get(e["id"])
            e["pct"] = 100 if p and p["completed"] else (int(p["position"] / p["duration"] * 100) if p and p["duration"] else 0)
        categories = [r[0] for r in conn.execute(
            "SELECT c.name FROM categories c JOIN content_categories cc ON cc.category_id=c.id WHERE cc.content_id=? AND c.visible=1", (item["id"],))]
        playable = [e for e in eps if e["has_video"]]
        resume_ep = None
        if profile and progress:
            last = max(progress.values(), key=lambda r: r["updated_at"])
            resume_ep = next((e for e in eps if e["id"] == last["episode_id"]), None)
            if resume_ep and last["completed"]:
                idx = eps.index(resume_ep)
                resume_ep = eps[idx + 1] if idx + 1 < len(eps) else None
        start_ep = resume_ep or (playable[0] if playable else None)
    similar = cat.similar_items(item, cat.load_items(kids=kids))
    return render_template("series_detail.html", item=item, seasons=seasons, season=current_season,
                           episodes=[e for e in eps if e["season_number"] == current_season], state=state, similar=similar,
                           categories=categories, start_ep=start_ep, resuming=bool(resume_ep and progress), my_rating=state["ratings"].get(item["id"]),
                           preview=not item["available"])


@bp.get("/serie/<int:sid>/episodio/<int:eid>")
def episode_legacy(sid, eid):
    return redirect(url_for("player.watch_episode", sid=sid, eid=eid), 301)
