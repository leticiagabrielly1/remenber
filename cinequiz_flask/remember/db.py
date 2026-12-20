"""Acesso ao SQLite e backups."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from flask import current_app, g, has_app_context


def connect(path=None):
    conn = sqlite3.connect(path or current_app.config["DB_PATH"], timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db():
    """Conexão com commit/rollback automáticos. Todas as consultas usam parâmetros (?).

    É reentrante dentro de uma requisição: se um bloco ``with db()`` chamar outra função que também
    usa ``db()`` (ex.: ``log_action``), a conexão aberta é reaproveitada. Isso evita duas conexões
    disputando o bloqueio de escrita do SQLite ("database is locked"). O commit acontece uma única
    vez, ao sair do bloco mais externo; se ele falhar, tudo sofre rollback.
    """
    shared = has_app_context()
    outer = g.get("_db_conn") if shared else None
    if outer is not None:
        yield outer
        return
    conn = connect()
    if shared:
        g._db_conn = conn
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if shared:
            g.pop("_db_conn", None)
        conn.close()


def backup_database(label="manual", db_path=None, backup_dir=None, keep=None):
    """Cópia consistente do SQLite (API de backup). Retorna o caminho do arquivo."""
    cfg = current_app.config if current_app else {}
    db_path = db_path or cfg["DB_PATH"]
    backup_dir = Path(backup_dir or cfg["BACKUP_DIR"])
    keep = keep or cfg.get("BACKUP_KEEP", 20)
    backup_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c for c in label if c.isalnum() or c in "-_")[:20] or "manual"
    target = backup_dir / f"remember-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}-{safe}.db"
    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    files = sorted(backup_dir.glob("remember-*.db"))
    for old in files[:-keep]:
        old.unlink(missing_ok=True)
    return target


def list_backups():
    d = Path(current_app.config["BACKUP_DIR"])
    if not d.exists():
        return []
    return [{"name": f.name, "size": f.stat().st_size,
             "date": datetime.fromtimestamp(f.stat().st_mtime).strftime("%d/%m/%Y %H:%M")}
            for f in sorted(d.glob("remember-*.db"), reverse=True)]
