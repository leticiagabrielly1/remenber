"""Configuração central do Remember (lida do ambiente / .env)."""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEV_SECRET = "dev-only-change-this-key"     # usada só quando SECRET_KEY não está definida (desenvolvimento)

AGE_CHOICES = ["Livre", "10", "12", "14", "16", "18"]
KIDS_AGES = {"Livre", "10"}              # perfis infantis só veem estas classificações
GENRE_SUGGESTIONS = ["Ação", "Animação", "Aventura", "Comédia", "Documentário", "Drama",
                     "Fantasia", "Ficção científica", "Romance", "Terror"]
MOVIE_ID_OFFSET = 10000                  # ID público de filme  = id da tabela + 10000
SERIES_ID_OFFSET = 20000                 # ID público de série  = id da tabela + 20000
MAX_PROFILES = 5
PAGE_SIZE = 10

QUALITIES = [("480p", 480), ("720p", 720), ("1080p", 1080), ("1440p", 1440), ("4K", 2160), ("original", 0)]
QUALITY_NAMES = [q for q, _ in QUALITIES]
QUALITY_RANK = dict(QUALITIES)
VIDEO_FORMATS = ["mp4", "hls", "webm"]
AUDIO_TYPES = ["original", "dublado", "comentário", "audiodescrição"]

AVATARS = [
    ("astro", "🧑‍🚀", "#2f7bff,#6a3df0"), ("raposa", "🦊", "#ff7a2f,#b8331c"),
    ("robo", "🤖", "#25c7d9,#2f4bff"), ("coruja", "🦉", "#8a5cff,#3b1d8f"),
    ("dragao", "🐲", "#2fd69a,#0a6b66"), ("gato", "🐱", "#f2c94c,#c2501f"),
    ("foguete", "🚀", "#ff4d8d,#5a2bd9"), ("panda", "🐼", "#9aa7ff,#2a3a7a"),
]
AVATAR_KEYS = [a[0] for a in AVATARS]


def load(overrides: dict | None = None) -> dict:
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env")
    except ImportError:  # python-dotenv é opcional
        pass
    secret = os.environ.get("SECRET_KEY")
    if not secret and os.environ.get("FLASK_ENV") == "production":
        raise RuntimeError("Configure uma SECRET_KEY forte no ambiente de produção.")
    cfg = {
        "SECRET_KEY": secret or DEV_SECRET,
        "DB_PATH": str(os.environ.get("CINEQUIZ_DB", BASE_DIR / "cinequiz.db")),
        "UPLOAD_DIR": str(BASE_DIR / "static" / "uploads"),
        "MEDIA_DIR": str(os.environ.get("MEDIA_DIR", BASE_DIR / "media")),
        "BACKUP_DIR": str(os.environ.get("BACKUP_DIR", BASE_DIR / "backups")),
        "MAX_IMAGE_BYTES": 4 * 1024 * 1024,
        "MAX_VIDEO_BYTES": int(os.environ.get("MAX_VIDEO_MB", "1024")) * 1024 * 1024,
        "MAX_CONTENT_LENGTH": 14 * 1024 * 1024,        # padrão; rotas de vídeo ampliam o limite
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.environ.get("COOKIE_SECURE", "0") == "1",
        "PERMANENT_SESSION_LIFETIME": timedelta(days=7),
        "SEED_DEMO": os.environ.get("SEED_DEMO", "1") == "1",
        "VLIBRAS": os.environ.get("VLIBRAS", "1") == "1",
        "BACKUP_KEEP": 20,
        "TRUST_PROXY": os.environ.get("TRUST_PROXY", "0") == "1",   # 1 quando estiver atrás de Nginx/Render/etc.
    }
    cfg.update(overrides or {})
    return cfg
