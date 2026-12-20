"""Leitura e validação dos formulários do painel."""
from __future__ import annotations

from ..config import AGE_CHOICES
from ..util import clean_trailer, clean_url, save_image


def positive_int(value, default=None, high=999):
    try:
        n = int(value)
        return n if 1 <= n <= high else default
    except (TypeError, ValueError):
        return default


def read_title_form(form, files, existing=None, is_series=False):
    """Retorna (dados, erros). Envio de imagens validado pelo conteúdo do arquivo."""
    errors, existing = [], existing or {}
    action = form.get("action", "save")
    data = {
        "title": form.get("title", "").strip(), "description": form.get("description", "").strip(),
        "genre": form.get("genre", "").strip(), "age": form.get("age", "Livre") if form.get("age", "Livre") in AGE_CHOICES else "Livre",
        "cast_list": form.get("cast_list", "").strip()[:400], "director": form.get("director", "").strip()[:120],
        "featured": 1 if form.get("featured") else 0,
        "available_from": form.get("available_from", "").strip()[:10], "available_until": form.get("available_until", "").strip()[:10],
    }
    if action == "publish":
        data["published"] = 1
    elif action == "draft":
        data["published"] = 0
    else:
        data["published"] = int(existing.get("published", 1)) if existing else 1
    if len(data["title"]) < 2 or len(data["title"]) > 120:
        errors.append(("title", "Informe um título com 2 a 120 caracteres."))
    if len(data["description"]) < 10:
        errors.append(("description", "A descrição precisa ter pelo menos 10 caracteres."))
    if not data["genre"] or len(data["genre"]) > 40:
        errors.append(("genre", "Informe o gênero (até 40 caracteres)."))
    try:
        data["year"] = int(form.get("year", ""))
        if not 1888 <= data["year"] <= 2100:
            raise ValueError
    except ValueError:
        data["year"] = 0
        errors.append(("year", "Informe um ano entre 1888 e 2100."))
    try:
        data["rating"] = float((form.get("rating") or "0").replace(",", "."))
        if not 0 <= data["rating"] <= 10:
            raise ValueError
    except ValueError:
        data["rating"] = 0
        errors.append(("rating", "A nota deve estar entre 0 e 10."))
    for f in ("available_from", "available_until"):
        if data[f]:
            import datetime
            try:
                datetime.date.fromisoformat(data[f])
            except ValueError:
                errors.append((f, "Use uma data válida (AAAA-MM-DD)."))
    data["trailer"], ok = clean_trailer(form.get("trailer"))
    if not ok:
        errors.append(("trailer", "Use o ID do YouTube (ex.: dQw4w9WgXcQ) ou o link do vídeo."))
    if not is_series:
        data["duration"] = form.get("duration", "").strip()[:30]
    for field, label in (("poster_url", "Pôster"), ("banner_url", "Banner")):
        uploaded, problem = save_image(files.get(f"{field}_file"), label)
        if problem:
            errors.append((field, problem))
        typed, ok = clean_url(form.get(field))
        if not ok:
            errors.append((field, f"{label}: informe um endereço http(s) válido."))
        data[field] = uploaded or (typed if form.get(field) is not None else existing.get(field, ""))
    return data, errors


def read_episode_form(form, files, existing=None):
    errors, existing = [], existing or {}
    data = {"title": form.get("title", "").strip(), "description": form.get("description", "").strip()[:1000],
            "duration": form.get("duration", "").strip()[:30], "published": 1 if form.get("published") else 0}
    data["number"] = positive_int(form.get("number"))
    if not data["number"]:
        errors.append(("number", "Informe o número do episódio (1 a 999)."))
    if len(data["title"]) < 2 or len(data["title"]) > 120:
        errors.append(("title", "Informe o nome do episódio (2 a 120 caracteres)."))
    for f, label in (("intro_start", "Início da introdução"), ("intro_end", "Fim da introdução")):
        raw = (form.get(f) or "0").strip() or "0"
        if not raw.isdigit() or int(raw) > 36000:
            errors.append((f, f"{label}: informe segundos (0 a 36000)."))
            data[f] = 0
        else:
            data[f] = int(raw)
    if data["intro_end"] and data["intro_end"] <= data["intro_start"]:
        errors.append(("intro_end", "O fim da introdução deve ser maior que o início."))
    uploaded, problem = save_image(files.get("thumb_file"), "Miniatura")
    if problem:
        errors.append(("thumb_url", problem))
    typed, ok = clean_url(form.get("thumb_url"))
    if not ok:
        errors.append(("thumb_url", "Miniatura: informe um endereço http(s) válido."))
    data["thumb_url"] = uploaded or (typed if form.get("thumb_url") is not None else existing.get("thumb_url", ""))
    return data, errors
