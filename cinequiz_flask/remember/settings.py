"""Configurações da plataforma (tabela settings) e registro de ações administrativas."""
from __future__ import annotations

from flask import g, has_request_context, request, session

from .db import db
from .migrations import DEFAULT_SETTINGS
from .util import utcnow


def all_settings() -> dict:
    if has_request_context() and "settings_cache" in g:
        return g.settings_cache
    with db() as conn:
        data = {**DEFAULT_SETTINGS, **{r["key"]: r["value"] for r in conn.execute("SELECT key,value FROM settings")}}
    if has_request_context():
        g.settings_cache = data
    return data


def get_setting(key, default=""):
    return all_settings().get(key, default)


def set_settings(values: dict):
    with db() as conn:
        for k, v in values.items():
            conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
    if has_request_context():
        g.pop("settings_cache", None)


def log_action(action: str, target: str = "", detail: str = ""):
    admin = session.get("admin_email", "sistema") if has_request_context() else "sistema"
    ip = request.remote_addr if has_request_context() else ""
    with db() as conn:
        conn.execute("INSERT INTO admin_logs(admin,action,target,detail,ip,created_at) VALUES(?,?,?,?,?,?)",
                     (admin, action[:60], str(target)[:120], detail[:500], ip or "", utcnow()))
