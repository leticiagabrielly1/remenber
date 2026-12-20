"""Migrações versionadas e idempotentes. Nunca apagam dados existentes.

v1  baseline     -> esquema original do Remember (bancos antigos entram aqui sem perder nada)
v2  streaming    -> perfis, vídeos, legendas, categorias, home, configurações, logs, visualizações...
v3  dados        -> importa os filmes demo para o banco, cria perfil padrão por usuário e copia
                    lista/histórico/avaliações antigos para o perfil (tabelas antigas ficam intactas)
"""
from __future__ import annotations

import re
import unicodedata

from .config import (AVATAR_KEYS, GENRE_SUGGESTIONS, MOVIE_ID_OFFSET, SERIES_ID_OFFSET)
from .util import utcnow


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


def _add_column(conn, table, column, ddl):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


# ------------------------------------------------------------------ v1
def v1_baseline(conn, ctx):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, year INTEGER NOT NULL, genre TEXT NOT NULL,
            age TEXT NOT NULL DEFAULT 'Livre', rating REAL NOT NULL DEFAULT 0, trailer TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, poster_url TEXT NOT NULL DEFAULT '', video_url TEXT NOT NULL DEFAULT '',
            published INTEGER NOT NULL DEFAULT 1, featured INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, remember INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL, movie_id INTEGER NOT NULL, PRIMARY KEY (user_id, movie_id),
            FOREIGN KEY (user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, score INTEGER NOT NULL,
            total INTEGER NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, body TEXT NOT NULL,
            created_at TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS reset_codes (
            email TEXT PRIMARY KEY, code_hash TEXT NOT NULL, expires_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS series (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, year INTEGER NOT NULL, genre TEXT NOT NULL,
            age TEXT NOT NULL DEFAULT 'Livre', rating REAL NOT NULL DEFAULT 0, trailer TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, poster_url TEXT NOT NULL DEFAULT '', banner_url TEXT NOT NULL DEFAULT '',
            cast_list TEXT NOT NULL DEFAULT '', published INTEGER NOT NULL DEFAULT 1,
            featured INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS seasons (
            id INTEGER PRIMARY KEY AUTOINCREMENT, series_id INTEGER NOT NULL, number INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT '', UNIQUE (series_id, number),
            FOREIGN KEY (series_id) REFERENCES series(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS episodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, season_id INTEGER NOT NULL, number INTEGER NOT NULL,
            title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', duration TEXT NOT NULL DEFAULT '',
            thumb_url TEXT NOT NULL DEFAULT '', video_url TEXT NOT NULL DEFAULT '',
            subtitle_url TEXT NOT NULL DEFAULT '', UNIQUE (season_id, number),
            FOREIGN KEY (season_id) REFERENCES seasons(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS watch_history (
            user_id INTEGER NOT NULL, content_id INTEGER NOT NULL, episode_id INTEGER, watched_at TEXT NOT NULL,
            PRIMARY KEY (user_id, content_id), FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS ratings (
            user_id INTEGER NOT NULL, content_id INTEGER NOT NULL,
            value INTEGER NOT NULL CHECK(value BETWEEN 0 AND 10), updated_at TEXT NOT NULL,
            PRIMARY KEY (user_id, content_id), FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);
    """)
    for col, ddl in [("banner_url", "TEXT NOT NULL DEFAULT ''"), ("director", "TEXT NOT NULL DEFAULT ''"),
                     ("cast_list", "TEXT NOT NULL DEFAULT ''"), ("duration", "TEXT NOT NULL DEFAULT ''"),
                     ("subtitle_url", "TEXT NOT NULL DEFAULT ''")]:
        _add_column(conn, "movies", col, ddl)
    _add_column(conn, "users", "active", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "chat_messages", "room_id", "INTEGER NOT NULL DEFAULT 1")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_room_id ON chat_messages(room_id, id)")
    if not conn.execute("SELECT 1 FROM rooms LIMIT 1").fetchone():
        conn.executemany("INSERT INTO rooms(slug,name,description) VALUES(?,?,?)", [
            ("geral", "Discussão geral", "Converse sobre filmes e séries."),
            ("ficcao-cientifica", "Ficção científica", "Viagens no tempo, espaço e futuros possíveis."),
            ("animacoes", "Animações", "Desenhos, anime e tudo que é feito de imaginação."),
        ])


# ------------------------------------------------------------------ v2
def v2_streaming(conn, ctx):
    # usuários
    _add_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'user'")
    _add_column(conn, "users", "email_verified", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "users", "verify_token", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "users", "last_login_at", "TEXT NOT NULL DEFAULT ''")
    # conteúdo
    for table in ("movies", "series"):
        _add_column(conn, table, "available_from", "TEXT NOT NULL DEFAULT ''")
        _add_column(conn, table, "available_until", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "movies", "legacy_id", "INTEGER")
    _add_column(conn, "series", "director", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "seasons", "published", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "episodes", "published", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "episodes", "intro_start", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "episodes", "intro_end", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "episodes", "duration_seconds", "INTEGER NOT NULL DEFAULT 0")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL,
            avatar TEXT NOT NULL DEFAULT 'astro', is_kid INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS idx_profiles_user ON profiles(user_id);
        CREATE TABLE IF NOT EXISTS my_list (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL, added_at TEXT NOT NULL,
            PRIMARY KEY (profile_id, content_id), FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS likes (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL, created_at TEXT NOT NULL,
            PRIMARY KEY (profile_id, content_id), FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS history (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL, episode_id INTEGER, watched_at TEXT NOT NULL,
            PRIMARY KEY (profile_id, content_id), FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS idx_history_profile_date ON history(profile_id, watched_at DESC);
        CREATE TABLE IF NOT EXISTS playback_progress (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL, episode_id INTEGER NOT NULL DEFAULT 0,
            position REAL NOT NULL DEFAULT 0, duration REAL NOT NULL DEFAULT 0, completed INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL, PRIMARY KEY (profile_id, content_id, episode_id),
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS idx_progress_profile ON playback_progress(profile_id, updated_at DESC);
        CREATE TABLE IF NOT EXISTS profile_ratings (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL,
            value INTEGER NOT NULL CHECK(value BETWEEN 0 AND 10), updated_at TEXT NOT NULL,
            PRIMARY KEY (profile_id, content_id), FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS recommendations (
            profile_id INTEGER NOT NULL, content_id INTEGER NOT NULL, score REAL NOT NULL, reason TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL, PRIMARY KEY (profile_id, content_id),
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS views (
            id INTEGER PRIMARY KEY AUTOINCREMENT, profile_id INTEGER, content_id INTEGER NOT NULL,
            episode_id INTEGER NOT NULL DEFAULT 0, genre TEXT NOT NULL DEFAULT '', viewed_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_views_content ON views(content_id);
        CREATE INDEX IF NOT EXISTS idx_views_date ON views(viewed_at);
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner_kind TEXT NOT NULL CHECK(owner_kind IN ('movie','episode')),
            owner_id INTEGER NOT NULL, url TEXT NOT NULL, quality TEXT NOT NULL DEFAULT 'original',
            format TEXT NOT NULL DEFAULT 'mp4', codec TEXT NOT NULL DEFAULT '', audio_lang TEXT NOT NULL DEFAULT 'pt-BR',
            audio_type TEXT NOT NULL DEFAULT 'original', created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_videos_owner ON videos(owner_kind, owner_id);
        CREATE TABLE IF NOT EXISTS subtitles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner_kind TEXT NOT NULL CHECK(owner_kind IN ('movie','episode')),
            owner_id INTEGER NOT NULL, lang TEXT NOT NULL DEFAULT 'pt-BR', label TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_subtitles_owner ON subtitles(owner_kind, owner_id);
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, slug TEXT NOT NULL UNIQUE,
            position INTEGER NOT NULL DEFAULT 0, visible INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS content_categories (
            content_id INTEGER NOT NULL, category_id INTEGER NOT NULL, PRIMARY KEY (content_id, category_id),
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS home_sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL DEFAULT '',
            position INTEGER NOT NULL DEFAULT 0, visible INTEGER NOT NULL DEFAULT 1, item_limit INTEGER NOT NULL DEFAULT 14);
        CREATE TABLE IF NOT EXISTS home_section_items (
            section_id INTEGER NOT NULL, content_id INTEGER NOT NULL, position INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (section_id, content_id), FOREIGN KEY (section_id) REFERENCES home_sections(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS banners (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL DEFAULT 'promo', title TEXT NOT NULL,
            subtitle TEXT NOT NULL DEFAULT '', image_url TEXT NOT NULL DEFAULT '', link_url TEXT NOT NULL DEFAULT '',
            content_id INTEGER, position INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS admin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, admin TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL DEFAULT '',
            detail TEXT NOT NULL DEFAULT '', ip TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_movies_published_created ON movies(published, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_series_published_created ON series(published, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_history_user_date ON watch_history(user_id, watched_at DESC);
        CREATE INDEX IF NOT EXISTS idx_quiz_user_date ON quiz_results(user_id, created_at DESC);
    """)


DEFAULT_SETTINGS = {
    "site_name": "Remember", "tagline": "histórias que ficam com você", "logo_url": "",
    "announcement": "", "maintenance": "0",
    "maintenance_message": "Estamos fazendo melhorias no Remember. Voltamos em instantes!",
    "allow_registration": "1",
}

DEFAULT_SECTIONS = [  # (título, tipo, fonte)
    ("Continuar assistindo", "continue", ""), ("Recomendados para você", "recommended", ""),
    ("Minha lista", "my_list", ""), ("Lançamentos", "releases", ""), ("Novidades", "new", ""),
    ("Filmes populares", "popular_movies", ""), ("Séries populares", "popular_series", ""),
    ("Mais assistidos", "most_watched", ""),
]


def seed_settings_and_home(conn):
    for k, v in DEFAULT_SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    if not conn.execute("SELECT 1 FROM home_sections LIMIT 1").fetchone():
        for pos, (title, kind, source) in enumerate(DEFAULT_SECTIONS, start=1):
            conn.execute("INSERT INTO home_sections(title,kind,source,position) VALUES(?,?,?,?)", (title, kind, source, pos * 10))


def sync_genre_categories(conn):
    """Garante uma categoria para cada gênero em uso e associa os títulos (sem tirar associações manuais)."""
    genres = {r[0] for r in conn.execute("SELECT genre FROM movies UNION SELECT genre FROM series")} | set(GENRE_SUGGESTIONS[:0])
    for g in sorted(genres):
        slug = slugify(g)
        cat = conn.execute("SELECT id FROM categories WHERE slug=?", (slug,)).fetchone()
        if not cat:
            pos = (conn.execute("SELECT COALESCE(MAX(position),0) FROM categories").fetchone()[0]) + 10
            cat = {"id": conn.execute("INSERT INTO categories(name,slug,position) VALUES(?,?,?)", (g, slug, pos)).lastrowid}
            for r in conn.execute("SELECT id FROM movies WHERE genre=?", (g,)).fetchall():
                conn.execute("INSERT OR IGNORE INTO content_categories VALUES(?,?)", (r["id"] + MOVIE_ID_OFFSET, cat["id"]))
            for r in conn.execute("SELECT id FROM series WHERE genre=?", (g,)).fetchall():
                conn.execute("INSERT OR IGNORE INTO content_categories VALUES(?,?)", (r["id"] + SERIES_ID_OFFSET, cat["id"]))
            conn.execute("INSERT INTO home_sections(title,kind,source,position) VALUES(?,?,?,?)",
                         (g, "category", str(cat["id"]), 1000 + pos))


# ------------------------------------------------------------------ v3
def _guess_format(url):
    return "hls" if ".m3u8" in url.lower() else ("webm" if url.lower().split("?")[0].endswith(".webm") else "mp4")


def _seed_demo_series(conn, ctx):
    """Série fictícia (A Estação). Se existirem os arquivos de teste em media/demo, cadastra vídeos reais gerados com ffmpeg."""
    from pathlib import Path
    now = utcnow()
    sid = conn.execute(
        """INSERT INTO series(title,year,genre,age,rating,trailer,description,cast_list,published,featured,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        ("A Estação (série de demonstração)", 2026, "Drama", "Livre", 8.0, "",
         "Série fictícia cadastrada para demonstrar temporadas, episódios e o player. Os vídeos são padrões de teste gerados "
         "localmente; no painel você pode cadastrar fontes autorizadas.", "Elenco fictício", 1, 0, now)).lastrowid
    media = Path(ctx.get("media_dir", "media")) / "demo"
    eps = {}
    for number, title, items in [
        (1, "Primeira temporada", [("Chegada", "A história começa em uma estação vazia.", 2, 5), ("Encontros", "Personagens se cruzam pela primeira vez.", 0, 0)]),
        (2, "Segunda temporada", [("Retorno", "Um novo ciclo começa.", 0, 0)]),
    ]:
        season_id = conn.execute("INSERT INTO seasons(series_id,number,title) VALUES(?,?,?)", (sid, number, title)).lastrowid
        for i, (ep_title, ep_desc, a, b) in enumerate(items, start=1):
            eps[(number, i)] = conn.execute(
                "INSERT INTO episodes(season_id,number,title,description,duration,intro_start,intro_end) VALUES(?,?,?,?,?,?,?)",
                (season_id, i, ep_title, ep_desc, "24 s" if (number, i) != (2, 1) else "", a, b)).lastrowid   # os vídeos de teste reais têm 24 s
    def vid(key, url, quality, fmt, lang="pt-BR", atype="original", codec="h264"):
        conn.execute("INSERT INTO videos(owner_kind,owner_id,url,quality,format,codec,audio_lang,audio_type,created_at) VALUES('episode',?,?,?,?,?,?,?,?)",
                     (eps[key], url, quality, fmt, codec, lang, atype, now))
    if (media / "ep1_480p.mp4").exists():
        vid((1, 1), "/midia/demo/ep1_480p.mp4", "480p", "mp4")
        if (media / "ep1_720p.mp4").exists():
            vid((1, 1), "/midia/demo/ep1_720p.mp4", "720p", "mp4")
        for lang, label in (("pt-BR", "Português (Brasil)"), ("en", "English")):
            if (media / f"ep1_{lang}.vtt").exists():
                conn.execute("INSERT INTO subtitles(owner_kind,owner_id,lang,label,url,created_at) VALUES('episode',?,?,?,?,?)",
                             (eps[(1, 1)], lang, label, f"/midia/demo/ep1_{lang}.vtt", now))
    if (media / "hls" / "ep2.m3u8").exists():
        vid((1, 2), "/midia/demo/hls/ep2.m3u8", "original", "hls")


def v3_data(conn, ctx):
    from demo_data import MOVIES
    from .demo_credits import credits_for
    now = utcnow()
    legacy_refs = any(conn.execute(f"SELECT 1 FROM {t} WHERE {c} < ? LIMIT 1", (MOVIE_ID_OFFSET,)).fetchone()
                      for t, c in (("favorites", "movie_id"), ("watch_history", "content_id"), ("ratings", "content_id")))
    id_map = {}
    if ctx.get("seed_demo", True) or legacy_refs:
        for m in MOVIES:
            row = conn.execute("SELECT id FROM movies WHERE legacy_id=?", (m["id"],)).fetchone()
            if not row:
                director, cast, duration = credits_for(m["id"])
                cur = conn.execute(
                    """INSERT INTO movies(title,year,genre,age,rating,trailer,description,published,featured,created_at,legacy_id,director,cast_list,duration)
                       VALUES(?,?,?,?,?,?,?,1,0,?,?,?,?,?)""",
                    (m["title"], m["year"], m["genre"], m["age"], float(m["rating"]), m["trailer"], m["description"], now, m["id"], director, cast, duration))
                row = {"id": cur.lastrowid}
            id_map[m["id"]] = row["id"] + MOVIE_ID_OFFSET
        # destaque inicial: os 5 primeiros demos (o admin troca depois)
        if not conn.execute("SELECT 1 FROM movies WHERE featured=1").fetchone() and not conn.execute("SELECT 1 FROM series WHERE featured=1").fetchone():
            conn.execute("UPDATE movies SET featured=1 WHERE legacy_id IN (2,3,4,1,5)")
    else:
        for r in conn.execute("SELECT id, legacy_id FROM movies WHERE legacy_id IS NOT NULL"):
            id_map[r["legacy_id"]] = r["id"] + MOVIE_ID_OFFSET
    remap = lambda cid: id_map.get(cid, cid) if cid < MOVIE_ID_OFFSET else cid

    # vídeo/legenda antigos (campo único) -> tabelas novas
    for table, kind, fields in (("movies", "movie", ("video_url", "subtitle_url")), ("episodes", "episode", ("video_url", "subtitle_url"))):
        for r in conn.execute(f"SELECT id, {fields[0]} AS v, {fields[1]} AS s FROM {table} WHERE {fields[0]}!='' OR {fields[1]}!=''").fetchall():
            if r["v"] and not conn.execute("SELECT 1 FROM videos WHERE owner_kind=? AND owner_id=? AND url=?", (kind, r["id"], r["v"])).fetchone():
                conn.execute("INSERT INTO videos(owner_kind,owner_id,url,quality,format,created_at) VALUES(?,?,?,?,?,?)",
                             (kind, r["id"], r["v"], "original", _guess_format(r["v"]), now))
            if r["s"] and not conn.execute("SELECT 1 FROM subtitles WHERE owner_kind=? AND owner_id=? AND url=?", (kind, r["id"], r["s"])).fetchone():
                conn.execute("INSERT INTO subtitles(owner_kind,owner_id,lang,label,url,created_at) VALUES(?,?,?,?,?,?)",
                             (kind, r["id"], "pt-BR", "Português (Brasil)", r["s"], now))

    # perfis padrão e dados por perfil
    for u in conn.execute("SELECT id,name,created_at FROM users").fetchall():
        if conn.execute("SELECT 1 FROM profiles WHERE user_id=?", (u["id"],)).fetchone():
            continue
        pid = conn.execute("INSERT INTO profiles(user_id,name,avatar,is_kid,created_at) VALUES(?,?,?,0,?)",
                           (u["id"], (u["name"] or "Perfil").split(" ")[0][:30] or "Perfil", AVATAR_KEYS[u["id"] % len(AVATAR_KEYS)], now)).lastrowid
        for r in conn.execute("SELECT movie_id FROM favorites WHERE user_id=?", (u["id"],)):
            conn.execute("INSERT OR IGNORE INTO my_list VALUES(?,?,?)", (pid, remap(r[0]), now))
        for r in conn.execute("SELECT content_id,episode_id,watched_at FROM watch_history WHERE user_id=?", (u["id"],)):
            conn.execute("INSERT OR IGNORE INTO history VALUES(?,?,?,?)", (pid, remap(r[0]), r[1], r[2]))
        for r in conn.execute("SELECT content_id,value,updated_at FROM ratings WHERE user_id=?", (u["id"],)):
            conn.execute("INSERT OR IGNORE INTO profile_ratings VALUES(?,?,?,?)", (pid, remap(r[0]), r[1], r[2]))
    conn.execute("UPDATE users SET email_verified=1 WHERE email_verified=0 AND verify_token=''")  # contas antigas já existiam

    if ctx.get("seed_demo", True) and not conn.execute("SELECT 1 FROM series LIMIT 1").fetchone():
        _seed_demo_series(conn, ctx)
    seed_settings_and_home(conn)
    sync_genre_categories(conn)


MIGRATIONS = [(1, "baseline", v1_baseline), (2, "streaming", v2_streaming), (3, "dados", v3_data)]


def run_migrations(conn, ctx=None, before_apply=None):
    ctx = ctx or {}
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
    done = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    pending = [m for m in MIGRATIONS if m[0] not in done]
    if pending and before_apply:
        before_apply(conn)
    for version, name, fn in pending:
        fn(conn, ctx)
        conn.execute("INSERT INTO schema_migrations VALUES(?,?,?)", (version, name, utcnow()))
        conn.commit()
    return [m[0] for m in pending]
