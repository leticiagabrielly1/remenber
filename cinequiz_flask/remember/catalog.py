"""Catálogo: leitura de filmes/séries, busca, filtros, populares, recomendações e continuar assistindo."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

from flask import g, has_request_context, url_for

from .config import KIDS_AGES, MOVIE_ID_OFFSET, QUALITY_RANK, SERIES_ID_OFFSET
from .db import db
from .util import today, utcnow

TYPE_LABELS = {"filme": "Filme", "serie": "Série", "animacao": "Animação", "documentario": "Documentário"}


def public_cid(kind, db_id):
    return db_id + (SERIES_ID_OFFSET if kind == "series" else MOVIE_ID_OFFSET)


def split_cid(cid):
    if cid >= SERIES_ID_OFFSET:
        return "series", cid - SERIES_ID_OFFSET
    if cid >= MOVIE_ID_OFFSET:
        return "movie", cid - MOVIE_ID_OFFSET
    return None, None


def norm(text) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", text).strip()


def content_type(kind, genre):
    if kind == "series":
        return "serie"
    g_ = norm(genre)
    return "animacao" if g_.startswith("anima") else "documentario" if g_.startswith("document") else "filme"


def _decorate(row, kind):
    d = dict(row)
    d["kind"], d["db_id"] = kind, d["id"]
    d["id"] = public_cid(kind, d["db_id"])
    d["rating"] = float(d.get("rating") or 0)
    for k in ("poster_url", "banner_url", "cast_list", "director", "duration", "trailer"):
        d[k] = d.get(k) or ""
    d["ctype"] = content_type(kind, d["genre"])
    d["type_label"] = TYPE_LABELS[d["ctype"]]
    thumb = f"https://img.youtube.com/vi/{d['trailer']}/hqdefault.jpg" if d["trailer"] else ""
    d["cover"] = d["poster_url"] or thumb
    d["banner"] = d["banner_url"] or (f"https://img.youtube.com/vi/{d['trailer']}/maxresdefault.jpg" if d["trailer"] else d["cover"])
    if has_request_context():
        d["url"] = url_for("browse.series_detail", sid=d["db_id"]) if kind == "series" else url_for("browse.movie_detail", cid=d["id"])
    d["hue"] = (sum(ord(c) for c in d["title"]) * 7) % 360
    return d


def load_items(conn=None, include_hidden=False, kids=False):
    """Todos os títulos visíveis (publicados e dentro da janela de disponibilidade)."""
    key = ("catalog", include_hidden, kids)
    if has_request_context() and key in g.__dict__:
        return g.__dict__[key]
    own = conn is None
    ctx = db() if own else None
    conn = ctx.__enter__() if own else conn
    try:
        items = []
        for kind, table in (("movie", "movies"), ("series", "series")):
            for row in conn.execute(f"SELECT * FROM {table} ORDER BY created_at DESC, id DESC").fetchall():
                items.append(_decorate(row, kind))
        views = dict(conn.execute("SELECT content_id, COUNT(*) FROM views GROUP BY content_id").fetchall())
        likes = dict(conn.execute("SELECT content_id, COUNT(*) FROM likes GROUP BY content_id").fetchall())
        lists = dict(conn.execute("SELECT content_id, COUNT(*) FROM my_list GROUP BY content_id").fetchall())
        avg = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT content_id, AVG(value), COUNT(*) FROM profile_ratings GROUP BY content_id")}
    finally:
        if own:
            ctx.__exit__(None, None, None)
    t = today()
    out = []
    for d in items:
        d["views"], d["likes"], d["listed"] = views.get(d["id"], 0), likes.get(d["id"], 0), lists.get(d["id"], 0)
        d["popularity"] = d["views"] + 3 * d["likes"] + 2 * d["listed"]
        d["user_rating"], d["user_rating_count"] = (round(avg[d["id"]][0], 1), avg[d["id"]][1]) if d["id"] in avg else (None, 0)
        d["available"] = bool(d["published"]) and (not d["available_from"] or d["available_from"] <= t) \
            and (not d["available_until"] or d["available_until"] >= t)
        if not include_hidden and not d["available"]:
            continue
        if kids and d["age"] not in KIDS_AGES:
            continue
        out.append(d)
    if has_request_context():
        g.__dict__[key] = out
    return out


def items_by_id(items):
    return {i["id"]: i for i in items}


def find_item(cid, include_hidden=False, kids=False):
    return items_by_id(load_items(include_hidden=include_hidden, kids=kids)).get(cid)


# ------------------------------------------------------------------ busca e filtros
def search_items(items, q):
    tokens = [t for t in norm(q).split(" ") if t]
    if not tokens:
        return items
    scored = []
    for it in items:
        title, genre, director = norm(it["title"]), norm(it["genre"]), norm(it["director"])
        cast, desc, kind = norm(it["cast_list"]), norm(it["description"]), norm(it["type_label"])
        hay = " ".join([title, genre, director, cast, desc, kind])
        if not all(t in hay for t in tokens):
            continue
        score = sum((10 if t in title else 0) + (6 if t in cast else 0) + (6 if t in director else 0) + (4 if t in genre else 0) + 1 for t in tokens)
        scored.append((score, it))
    scored.sort(key=lambda p: (-p[0], -p[1]["popularity"]))
    return [it for _, it in scored]


def apply_filters(items, args):
    genre, tipo = args.get("genero", ""), args.get("tipo", "")
    year, min_rating = args.get("ano", type=int), args.get("nota", type=float)
    order = args.get("ordem", "relevancia")
    if genre:
        items = [m for m in items if m["genre"] == genre]
    if year:
        items = [m for m in items if m["year"] == year]
    if min_rating is not None:
        items = [m for m in items if m["rating"] >= max(0, min(10, min_rating))]
    tipo = {"movie": "filme", "series": "serie"}.get(tipo, tipo)
    if tipo == "filme":                       # "Filmes" inclui animações e documentários em formato de filme
        items = [m for m in items if m["kind"] == "movie"]
    elif tipo in TYPE_LABELS:
        items = [m for m in items if m["ctype"] == tipo]
    if args.get("q", "").strip():
        items = search_items(items, args["q"])
    items = list(items)
    if order == "ano":
        items.sort(key=lambda m: -int(m["year"] or 0))
    elif order == "nota":
        items.sort(key=lambda m: -m["rating"])
    elif order == "popularidade":
        items.sort(key=lambda m: (-m["popularity"], -m["rating"]))
    elif order == "recentes":
        items.sort(key=lambda m: m["created_at"], reverse=True)
    elif order == "titulo":
        items.sort(key=lambda m: norm(m["title"]))
    return items


# ------------------------------------------------------------------ séries / mídia
def series_episodes(conn, sid, include_hidden=False):
    extra = "" if include_hidden else " AND s.published=1 AND e.published=1"
    return [dict(r) for r in conn.execute(
        f"""SELECT e.*, s.number AS season_number, s.title AS season_title, s.series_id FROM episodes e
            JOIN seasons s ON s.id=e.season_id WHERE s.series_id=?{extra} ORDER BY s.number, e.number""", (sid,))]


def video_sources(conn, kind, owner_id):
    rows = [dict(r) for r in conn.execute("SELECT * FROM videos WHERE owner_kind=? AND owner_id=?", (kind, owner_id))]
    rows.sort(key=lambda v: (v["audio_lang"], -QUALITY_RANK.get(v["quality"], 0)))
    for v in rows:
        v["label"] = v["quality"] if v["quality"] != "original" else "Original"
    return rows


def subtitle_tracks(conn, kind, owner_id):
    return [dict(r) for r in conn.execute("SELECT * FROM subtitles WHERE owner_kind=? AND owner_id=? ORDER BY label", (kind, owner_id))]


def has_video(conn, kind, owner_id):
    return bool(conn.execute("SELECT 1 FROM videos WHERE owner_kind=? AND owner_id=? LIMIT 1", (kind, owner_id)).fetchone())


def format_clock(seconds):
    seconds = int(seconds or 0)
    h, m = divmod(seconds // 60, 60)
    return f"{h}h {m:02d}min" if h else f"{m} min"


# ------------------------------------------------------------------ biblioteca do perfil
def profile_state(conn, profile_id):
    """Conjuntos usados para marcar botões (lista, curtidos) e notas do perfil."""
    return {
        "list": {r[0] for r in conn.execute("SELECT content_id FROM my_list WHERE profile_id=?", (profile_id,))},
        "likes": {r[0] for r in conn.execute("SELECT content_id FROM likes WHERE profile_id=?", (profile_id,))},
        "ratings": dict(conn.execute("SELECT content_id, value FROM profile_ratings WHERE profile_id=?", (profile_id,)).fetchall()),
    }


def continue_watching(conn, profile_id, by_id, limit=20):
    """Títulos que o perfil começou e não terminou (séries: o episódio em andamento ou o próximo)."""
    rows = conn.execute("""SELECT * FROM playback_progress WHERE profile_id=? ORDER BY updated_at DESC""", (profile_id,)).fetchall()
    seen, out = set(), []
    for r in rows:
        cid = r["content_id"]
        if cid in seen or cid not in by_id:
            continue
        item = dict(by_id[cid])
        pct = int(min(100, (r["position"] / r["duration"]) * 100)) if r["duration"] else 0
        if item["kind"] == "movie":
            seen.add(cid)
            if r["completed"] or r["position"] < 5:
                continue
            item.update(progress=pct, resume_url=url_for("player.watch_movie", cid=cid), resume_label=f"{format_clock(max(r['duration'] - r['position'], 0))} restantes")
        else:
            eps = series_episodes(conn, item["db_id"])
            idx = next((i for i, e in enumerate(eps) if e["id"] == r["episode_id"]), None)
            if idx is None:
                continue                    # episódio removido/despublicado: olha o registro anterior da série
            if r["completed"]:
                seen.add(cid)
                if idx + 1 >= len(eps):
                    continue                # terminou o último episódio
                idx, pct = idx + 1, 0
            elif r["position"] < 5:
                continue                    # abriu e saiu: considera o registro anterior (ex.: o episódio concluído antes dele)
            else:
                seen.add(cid)
            ep = eps[idx]
            item.update(progress=pct, resume_url=url_for("player.watch_episode", sid=item["db_id"], eid=ep["id"]),
                        resume_label=f"T{ep['season_number']}:E{ep['number']} · {ep['title']}")
        out.append(item)
        if len(out) >= limit:
            break
    return out


# ------------------------------------------------------------------ recomendações
def similar_items(item, items, limit=12):
    cast = {norm(c) for c in item["cast_list"].split(",") if c.strip()}
    scored = []
    for o in items:
        if o["id"] == item["id"]:
            continue
        s = (4 if o["genre"] == item["genre"] else 0) + (3 if item["director"] and o["director"] == item["director"] else 0)
        s += len(cast & {norm(c) for c in o["cast_list"].split(",") if c.strip()}) * 2
        s += 1 if o["kind"] == item["kind"] else 0
        s += o["rating"] / 10
        if s >= 4:
            scored.append((s, o))
    scored.sort(key=lambda p: -p[0])
    return [o for _, o in scored[:limit]]


def recommend(conn, profile_id, items, limit=20, store=True):
    """Gêneros assistidos + curtidos + lista + avaliações + histórico + semelhança (diretor/elenco)."""
    by_id = items_by_id(items)
    weights = Counter()      # content_id -> peso de interesse
    for r in conn.execute("SELECT content_id FROM history WHERE profile_id=?", (profile_id,)):
        weights[r[0]] += 1
    for r in conn.execute("SELECT content_id FROM playback_progress WHERE profile_id=? AND completed=1", (profile_id,)):
        weights[r[0]] += 1
    for r in conn.execute("SELECT content_id FROM my_list WHERE profile_id=?", (profile_id,)):
        weights[r[0]] += 2
    for r in conn.execute("SELECT content_id FROM likes WHERE profile_id=?", (profile_id,)):
        weights[r[0]] += 3
    for r in conn.execute("SELECT content_id, value FROM profile_ratings WHERE profile_id=?", (profile_id,)):
        weights[r[0]] += 3 if r[1] >= 8 else 1 if r[1] >= 6 else -3 if r[1] <= 4 else 0
    # não recomendar o que o perfil já conhece: assistiu, curtiu, avaliou ou guardou na lista
    seen = {r[0] for r in conn.execute(
        "SELECT content_id FROM history WHERE profile_id=? UNION SELECT content_id FROM likes WHERE profile_id=? "
        "UNION SELECT content_id FROM profile_ratings WHERE profile_id=? UNION SELECT content_id FROM my_list WHERE profile_id=?",
        (profile_id,) * 4)}
    genre_w, dir_w, cast_w = Counter(), Counter(), Counter()
    for cid, w in weights.items():
        it = by_id.get(cid)
        if not it:
            continue
        genre_w[it["genre"]] += w
        if it["director"]:
            dir_w[it["director"]] += w
        for c in it["cast_list"].split(","):
            if c.strip():
                cast_w[norm(c)] += w
    ranked = []
    for it in items:
        if it["id"] in seen:
            continue
        score = genre_w[it["genre"]] + 0.7 * dir_w.get(it["director"], 0) + sum(0.3 * cast_w.get(norm(c), 0) for c in it["cast_list"].split(",") if c.strip())
        score += it["rating"] / 10 * 2 + math.log1p(it["popularity"]) * 0.3
        reason = ""
        if genre_w[it["genre"]] > 0:
            src = max((by_id[c] for c, w in weights.items() if c in by_id and w > 0 and by_id[c]["genre"] == it["genre"]),
                      key=lambda x: weights[x["id"]], default=None)
            reason = f"Porque você gostou de {src['title']}" if src else f"Porque você curte {it['genre']}"
        ranked.append((score, it, reason or "Em alta no Remember"))
    ranked.sort(key=lambda p: -p[0])
    ranked = ranked[:limit]
    if store:
        conn.execute("DELETE FROM recommendations WHERE profile_id=?", (profile_id,))
        now = utcnow()
        conn.executemany("INSERT INTO recommendations VALUES(?,?,?,?,?)", [(profile_id, it["id"], s, rs, now) for s, it, rs in ranked])
    out = []
    for s, it, rs in ranked:
        d = dict(it)
        d["reason"] = rs
        out.append(d)
    return out
