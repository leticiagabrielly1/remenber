"""Remember — plataforma de streaming (Flask + SQLite)."""
from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session

from . import config
from .db import backup_database, connect


def init_db(app):
    """Aplica as migrações pendentes. Faz backup automático antes se já existirem dados."""
    path = Path(app.config["DB_PATH"])
    existed = path.exists() and path.stat().st_size > 0
    from .migrations import run_migrations
    conn = connect(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")

        def snapshot(_conn):
            if existed:
                backup_database("pre-migracao", db_path=path, backup_dir=app.config["BACKUP_DIR"], keep=app.config["BACKUP_KEEP"])
        applied = run_migrations(conn, {"seed_demo": app.config["SEED_DEMO"], "media_dir": app.config["MEDIA_DIR"]}, before_apply=snapshot)
    finally:
        conn.close()
    if applied:
        app.logger.info("Migrações aplicadas: %s", applied)


def create_app(overrides: dict | None = None) -> Flask:
    root = config.BASE_DIR
    app = Flask(__name__, template_folder=str(root / "templates"), static_folder=str(root / "static"))
    app.config.update(config.load(overrides))
    if not app.config.get("TESTING"):
        # Sem isso o Flask só mostra avisos (WARNING) e o "e-mail local" com o código de recuperação nunca apareceria no terminal.
        app.logger.setLevel(logging.INFO)
        if app.config["SECRET_KEY"] == config.DEV_SECRET:
            app.logger.warning("SECRET_KEY não definida: usando uma chave de desenvolvimento. Rode  python configurar_env.py  antes de publicar o site.")
        if not (os.environ.get("ADMIN_EMAIL") and os.environ.get("ADMIN_PASSWORD_HASH")):
            app.logger.warning("Administrador principal não configurado (ADMIN_EMAIL e ADMIN_PASSWORD_HASH): rode  python configurar_env.py  para entrar em /admin/login.")
    if app.config["TRUST_PROXY"]:      # IP real, esquema https e host corretos atrás de um proxy reverso
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from . import security
    from .auth import bp as auth_bp
    from .profiles import bp as profiles_bp
    from .browse import bp as browse_bp
    from .player import bp as player_bp
    from .library import bp as library_bp
    from .social import bp as social_bp
    from .admin import bp as admin_bp
    for bp in (auth_bp, profiles_bp, browse_bp, player_bp, library_bp, social_bp, admin_bp):
        app.register_blueprint(bp)

    with app.app_context():
        init_db(app)

    @app.before_request
    def _guard():
        resp = security.csrf_protect()
        if resp is not None:
            return resp
        from .settings import get_setting
        if get_setting("maintenance") == "1" and request.endpoint and not request.endpoint.startswith(("static", "admin.")) \
                and not security.admin_role():
            if request.path.startswith("/api/"):
                return jsonify(ok=False, message=get_setting("maintenance_message")), 503
            return render_template("maintenance.html"), 503
        return None

    app.after_request(security.security_headers)
    app.jinja_env.globals["avatar_info"] = security.avatar_info
    app.jinja_env.filters["localtime"] = security.localtime

    @app.context_processor
    def _globals():
        from .settings import all_settings
        from .catalog import TYPE_LABELS
        user = security.current_user()
        profile = security.current_profile() if user else None
        return {"user": user, "profile": profile, "csrf_token": security.ensure_csrf(), "site": all_settings(),
                "vlibras_enabled": app.config["VLIBRAS"], "is_admin_session": bool(security.admin_role()),
                "avatar_info": security.avatar_info, "type_labels": TYPE_LABELS,
                "role_labels": security.ROLE_LABELS, "admin_perms": security.PERMISSIONS.get(security.admin_role() or "", set())}

    for code, msg in ((400, "A solicitação não pôde ser validada. Volte e tente novamente."), (403, "Você não tem acesso a esta página."),
                      (404, "Página não encontrada."),
                      (413, "O envio passou do limite de tamanho permitido.")):
        def handler(_e, code=code, msg=msg):
            if request.path.startswith("/api/"):
                return jsonify(ok=False, message=msg), code
            return render_template("error.html", code=code, message=msg), code
        app.register_error_handler(code, handler)

    return app
