"""Funções de apoio: datas, validação, uploads."""
from __future__ import annotations

import re
import secrets
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse

from flask import current_app

UPLOAD_URL_PREFIX = "/static/uploads/"
MEDIA_URL_PREFIX = "/midia/"
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
YOUTUBE_RE = re.compile(r"^[A-Za-z0-9_-]{6,15}$")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def valid_email(value: str) -> bool:
    return bool(value) and len(value) <= 254 and bool(EMAIL_RE.match(value))


def safe_next(target: str | None, default: str = "/") -> str:
    """Só aceita caminhos internos (evita redirecionamento aberto)."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default


def clean_trailer(value):
    value = (value or "").strip()
    if not value:
        return "", True
    match = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{6,15})", value)
    candidate = match.group(1) if match else value
    return (candidate, True) if YOUTUBE_RE.match(candidate) else ("", False)


def clean_url(value, allow_local=True):
    """Aceita http(s) ou um arquivo já enviado (/static/uploads, /midia)."""
    value = (value or "").strip()
    if not value:
        return "", True
    if re.match(r"^https?://[^\s]+$", value, re.I) and urlparse(value).netloc:
        return value, True
    if allow_local and (value.startswith(UPLOAD_URL_PREFIX) or value.startswith(MEDIA_URL_PREFIX)) and ".." not in value:
        return value, True
    return "", False


def image_kind(head: bytes):
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def video_kind(head: bytes):
    if head[4:8] == b"ftyp":
        return "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


def save_image(file_storage, label):
    """Valida pelo conteúdo e grava um upload de imagem. Retorna (url, erro)."""
    if not file_storage or not file_storage.filename:
        return "", None
    limit = current_app.config["MAX_IMAGE_BYTES"]
    data = file_storage.read(limit + 1)
    if len(data) > limit:
        return "", f"{label}: a imagem passa de {limit // (1024 * 1024)} MB."
    kind = image_kind(data[:16])
    if not kind:
        return "", f"{label}: use uma imagem PNG, JPG ou WEBP válida."
    folder = Path(current_app.config["UPLOAD_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(12)}.{kind}"
    (folder / name).write_bytes(data)
    return UPLOAD_URL_PREFIX + name, None


def save_video(file_storage, label="Vídeo"):
    """Grava vídeo (MP4/WebM validado pelo conteúdo) em MEDIA_DIR, em blocos. Retorna (url, formato, erro)."""
    if not file_storage or not file_storage.filename:
        return "", "", None
    stream = file_storage.stream
    head = stream.read(16)
    kind = video_kind(head)
    if not kind:
        return "", "", f"{label}: envie um arquivo MP4 ou WebM válido."
    limit = current_app.config["MAX_VIDEO_BYTES"]
    folder = Path(current_app.config["MEDIA_DIR"]) / "videos"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(12)}.{kind}"
    path = folder / name
    size = len(head)
    with open(path, "wb") as out:
        out.write(head)
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                out.close()
                path.unlink(missing_ok=True)
                return "", "", f"{label}: o arquivo passa de {limit // (1024 * 1024)} MB."
            out.write(chunk)
    return f"{MEDIA_URL_PREFIX}videos/{name}", kind, None


def srt_to_vtt(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    text = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", text)
    return "WEBVTT\n\n" + text


def save_subtitle(file_storage, label="Legenda"):
    """Aceita .vtt ou .srt (convertido para WebVTT). Retorna (url, erro)."""
    if not file_storage or not file_storage.filename:
        return "", None
    data = file_storage.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        return "", f"{label}: o arquivo passa de 2 MB."
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except UnicodeDecodeError:
            return "", f"{label}: codificação de texto não reconhecida."
    if not text.lstrip().startswith("WEBVTT"):
        if not file_storage.filename.lower().endswith(".srt") or "-->" not in text:
            return "", f"{label}: envie um arquivo .vtt ou .srt válido."
        text = srt_to_vtt(text)
    folder = Path(current_app.config["MEDIA_DIR"]) / "subtitles"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(12)}.vtt"
    (folder / name).write_text(text, encoding="utf-8")
    return f"{MEDIA_URL_PREFIX}subtitles/{name}", None


def remove_upload(url):
    """Apaga arquivo local enviado (imagem, vídeo ou legenda); ignora URLs externas."""
    if not url:
        return
    if url.startswith(UPLOAD_URL_PREFIX):
        root, rel = Path(current_app.config["UPLOAD_DIR"]), url[len(UPLOAD_URL_PREFIX):]
    elif url.startswith(MEDIA_URL_PREFIX):
        root, rel = Path(current_app.config["MEDIA_DIR"]), url[len(MEDIA_URL_PREFIX):]
    else:
        return
    path = (root / rel).resolve()
    if root.resolve() in path.parents and path.is_file():
        path.unlink(missing_ok=True)


def send_email(to: str, subject: str, body: str) -> bool:
    """Envia por SMTP quando configurado; senão registra no terminal (modo local)."""
    import os
    host = os.environ.get("SMTP_HOST")
    if not host:
        current_app.logger.info("\n==== E-MAIL LOCAL (SMTP não configurado: nada foi enviado) ====\nPara: %s\nAssunto: %s\n%s\n====", to, subject, body)
        return False
    message = EmailMessage()
    message["Subject"], message["To"] = subject, to
    message["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", ""))
    message.set_content(body)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=15) as server:
        server.starttls()
        server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(message)
    return True
