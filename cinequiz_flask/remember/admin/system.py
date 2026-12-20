"""Configurações gerais, registros de ações e backup do SQLite."""
from __future__ import annotations

import re

from flask import abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from ..db import backup_database, db, list_backups
from ..security import admin_required
from ..settings import all_settings, log_action, set_settings
from ..util import remove_upload, save_image
from . import bp


@bp.route("/configuracoes", methods=["GET", "POST"])
@admin_required("settings")
def settings_page():
    current = all_settings()
    if request.method == "POST":
        f = request.form
        name = f.get("site_name", "").strip()
        if not 2 <= len(name) <= 30:
            flash("O nome da plataforma deve ter de 2 a 30 caracteres.", "error")
            return redirect(url_for("admin.settings_page"))
        values = {"site_name": name, "tagline": f.get("tagline", "").strip()[:80], "announcement": f.get("announcement", "").strip()[:240],
                  "maintenance": "1" if f.get("maintenance") else "0", "allow_registration": "1" if f.get("allow_registration") else "0",
                  "maintenance_message": f.get("maintenance_message", "").strip()[:240] or current["maintenance_message"]}
        uploaded, problem = save_image(request.files.get("logo_file"), "Logotipo")
        if problem:
            flash(problem, "error")
            return redirect(url_for("admin.settings_page"))
        if uploaded:
            values["logo_url"] = uploaded
            remove_upload(current["logo_url"])
        elif f.get("remove_logo"):
            values["logo_url"] = ""
            remove_upload(current["logo_url"])
        set_settings(values)
        log_action("alterar configurações", "settings", f"manutenção={values['maintenance']}")
        flash("Configurações salvas.", "success")
        return redirect(url_for("admin.settings_page"))
    return render_template("admin/settings.html", s=current, backups=list_backups())


@bp.post("/backup")
@admin_required("backup")
def backup_create():
    path = backup_database("manual")
    log_action("backup", path.name)
    flash(f"Backup criado: {path.name}", "success")
    return redirect(url_for("admin.settings_page") + "#backup")


@bp.get("/backup/<name>")
@admin_required("backup")
def backup_download(name):
    if not re.fullmatch(r"remember-[0-9\-]+-[A-Za-z0-9_\-]+\.db", name):
        abort(404)
    log_action("baixar backup", name)
    return send_from_directory(current_app.config["BACKUP_DIR"], name, as_attachment=True)


@bp.get("/registros")
@admin_required("logs")
def logs():
    page = max(1, request.args.get("pagina", 1, type=int))
    with db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM admin_logs").fetchone()[0]
        rows = conn.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT 50 OFFSET ?", ((page - 1) * 50,)).fetchall()
    return render_template("admin/logs.html", logs=rows, page=page, pages=max(1, -(-total // 50)), total=total)
