"""Categorias, página inicial (seções, destaques) e banners."""
from __future__ import annotations

from flask import abort, flash, redirect, render_template, request, url_for

from .. import catalog as cat
from ..db import db
from ..migrations import slugify
from ..security import admin_required
from ..settings import log_action
from ..util import clean_url, remove_upload, save_image, utcnow
from . import bp

SECTION_KINDS = {
    "continue": "Continuar assistindo (por perfil)", "recommended": "Recomendados para você (por perfil)", "my_list": "Minha lista (por perfil)",
    "releases": "Lançamentos (anos mais recentes)", "new": "Novidades (adicionados recentemente)", "popular_movies": "Filmes populares",
    "popular_series": "Séries populares", "most_watched": "Mais assistidos", "category": "Categoria", "manual": "Seleção manual",
}


def _renumber(conn, table):
    for i, r in enumerate(conn.execute(f"SELECT id FROM {table} ORDER BY position, id").fetchall(), start=1):
        conn.execute(f"UPDATE {table} SET position=? WHERE id=?", (i * 10, r["id"]))


def move(table, rid, direction):
    if direction not in {"acima", "abaixo"}:
        abort(404)
    with db() as conn:
        _renumber(conn, table)           # posições únicas e espaçadas; depois troca com o vizinho
        row = conn.execute(f"SELECT id,position FROM {table} WHERE id=?", (rid,)).fetchone() or abort(404)
        op, order = ("<", "DESC") if direction == "acima" else (">", "ASC")
        other = conn.execute(f"SELECT id,position FROM {table} WHERE position{op}? ORDER BY position {order} LIMIT 1", (row["position"],)).fetchone()
        if other:
            conn.execute(f"UPDATE {table} SET position=? WHERE id=?", (other["position"], rid))
            conn.execute(f"UPDATE {table} SET position=? WHERE id=?", (row["position"], other["id"]))


# ------------------------------------------------------------------ categorias
@bp.get("/categorias")
@admin_required("content")
def categories():
    with db() as conn:
        rows = conn.execute("""SELECT c.*, (SELECT COUNT(*) FROM content_categories cc WHERE cc.category_id=c.id) AS total
                               FROM categories c ORDER BY position, id""").fetchall()
    return render_template("admin/categories.html", categories=rows)


@bp.post("/categorias")
@admin_required("content")
def category_create():
    name = request.form.get("name", "").strip()
    if not 2 <= len(name) <= 40:
        flash("Informe o nome da categoria (2 a 40 caracteres).", "error")
        return redirect(url_for("admin.categories"))
    slug = slugify(name)
    with db() as conn:
        if conn.execute("SELECT 1 FROM categories WHERE slug=?", (slug,)).fetchone():
            flash("Já existe uma categoria com esse nome.", "error")
        else:
            pos = conn.execute("SELECT COALESCE(MAX(position),0)+10 FROM categories").fetchone()[0]
            cid = conn.execute("INSERT INTO categories(name,slug,position) VALUES(?,?,?)", (name, slug, pos)).lastrowid
            log_action("criar categoria", f"category:{cid}", name)
            flash("Categoria criada. Associe títulos a ela.", "success")
            return redirect(url_for("admin.category_edit", cid=cid))
    return redirect(url_for("admin.categories"))


@bp.route("/categorias/<int:cid>/editar", methods=["GET", "POST"])
@admin_required("content")
def category_edit(cid):
    with db() as conn:
        category = conn.execute("SELECT * FROM categories WHERE id=?", (cid,)).fetchone() or abort(404)
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            if not 2 <= len(name) <= 40:
                flash("Informe o nome da categoria (2 a 40 caracteres).", "error")
            else:
                slug = slugify(name)
                if conn.execute("SELECT 1 FROM categories WHERE slug=? AND id!=?", (slug, cid)).fetchone():
                    flash("Já existe outra categoria com esse nome.", "error")
                else:
                    conn.execute("UPDATE categories SET name=?, slug=?, visible=? WHERE id=?", (name, slug, 1 if request.form.get("visible") else 0, cid))
                    conn.execute("DELETE FROM content_categories WHERE category_id=?", (cid,))
                    valid = {i["id"] for i in cat.load_items(conn, include_hidden=True)}
                    for x in request.form.getlist("items"):
                        if x.isdigit() and int(x) in valid:
                            conn.execute("INSERT OR IGNORE INTO content_categories VALUES(?,?)", (int(x), cid))
                    conn.execute("UPDATE home_sections SET title=? WHERE kind='category' AND source=? AND title=?", (name, str(cid), category["name"]))
                    log_action("editar categoria", f"category:{cid}", name)
                    flash("Categoria atualizada.", "success")
                    return redirect(url_for("admin.categories"))
        selected = {r[0] for r in conn.execute("SELECT content_id FROM content_categories WHERE category_id=?", (cid,))}
        items = sorted(cat.load_items(conn, include_hidden=True), key=lambda i: cat.norm(i["title"]))
    return render_template("admin/category_form.html", category=category, items=items, selected=selected)


@bp.post("/categorias/<int:cid>/mover/<direction>")
@admin_required("content")
def category_move(cid, direction):
    move("categories", cid, direction)
    return redirect(url_for("admin.categories"))


@bp.post("/categorias/<int:cid>/excluir")
@admin_required("content")
def category_delete(cid):
    with db() as conn:
        row = conn.execute("SELECT name FROM categories WHERE id=?", (cid,)).fetchone() or abort(404)
        conn.execute("DELETE FROM categories WHERE id=?", (cid,))
        conn.execute("DELETE FROM home_sections WHERE kind='category' AND source=?", (str(cid),))
    log_action("excluir categoria", f"category:{cid}", row["name"])
    flash("Categoria excluída (os títulos continuam no catálogo).", "success")
    return redirect(url_for("admin.categories"))


# ------------------------------------------------------------------ página inicial
@bp.get("/home")
@admin_required("content")
def home_manager():
    with db() as conn:
        sections = conn.execute("SELECT * FROM home_sections ORDER BY position, id").fetchall()
        cats = {str(c["id"]): c["name"] for c in conn.execute("SELECT id,name FROM categories")}
        banners = conn.execute("SELECT * FROM banners ORDER BY kind, position, id").fetchall()
        all_cats = conn.execute("SELECT id,name FROM categories ORDER BY position").fetchall()
        items = sorted(cat.load_items(conn, include_hidden=True), key=lambda i: cat.norm(i["title"]))
    return render_template("admin/home.html", sections=sections, section_kinds=SECTION_KINDS, cat_names=cats, banners=banners,
                           all_categories=all_cats, items=items, featured=[i for i in items if i["featured"]])


@bp.post("/home/secoes")
@admin_required("content")
def section_create():
    kind, title = request.form.get("kind", ""), request.form.get("title", "").strip()[:60]
    source = request.form.get("source", "")
    if kind not in SECTION_KINDS:
        abort(400)
    with db() as conn:
        if kind == "category":
            row = conn.execute("SELECT id,name FROM categories WHERE id=?", (source,)).fetchone()
            if not row:
                flash("Escolha uma categoria.", "error")
                return redirect(url_for("admin.home_manager"))
            source, title = str(row["id"]), title or row["name"]
        else:
            source, title = "", title or SECTION_KINDS[kind].split(" (")[0]
        pos = conn.execute("SELECT COALESCE(MAX(position),0)+10 FROM home_sections").fetchone()[0]
        sid = conn.execute("INSERT INTO home_sections(title,kind,source,position) VALUES(?,?,?,?)", (title, kind, source, pos)).lastrowid
    log_action("criar seção", f"section:{sid}", title)
    flash("Seção adicionada à página inicial.", "success")
    return redirect(url_for("admin.section_items", sid=sid) if kind == "manual" else url_for("admin.home_manager"))


@bp.post("/home/secoes/<int:sid>/editar")
@admin_required("content")
def section_edit(sid):
    title = request.form.get("title", "").strip()[:60]
    limit = request.form.get("item_limit", type=int) or 14
    with db() as conn:
        conn.execute("UPDATE home_sections SET title=COALESCE(NULLIF(?,''),title), item_limit=?, visible=? WHERE id=?",
                     (title, max(1, min(40, limit)), 1 if request.form.get("visible") else 0, sid))
    flash("Seção atualizada.", "success")
    return redirect(url_for("admin.home_manager"))


@bp.post("/home/secoes/<int:sid>/mover/<direction>")
@admin_required("content")
def section_move(sid, direction):
    move("home_sections", sid, direction)
    return redirect(url_for("admin.home_manager"))


@bp.post("/home/secoes/<int:sid>/excluir")
@admin_required("content")
def section_delete(sid):
    with db() as conn:
        conn.execute("DELETE FROM home_sections WHERE id=?", (sid,))
    log_action("excluir seção", f"section:{sid}")
    flash("Seção removida.", "success")
    return redirect(url_for("admin.home_manager"))


@bp.route("/home/secoes/<int:sid>/itens", methods=["GET", "POST"])
@admin_required("content")
def section_items(sid):
    with db() as conn:
        section = conn.execute("SELECT * FROM home_sections WHERE id=? AND kind='manual'", (sid,)).fetchone() or abort(404)
        items = sorted(cat.load_items(conn, include_hidden=True), key=lambda i: cat.norm(i["title"]))
        if request.method == "POST":
            valid = {i["id"] for i in items}
            chosen = [int(x) for x in request.form.getlist("items") if x.isdigit() and int(x) in valid]
            conn.execute("DELETE FROM home_section_items WHERE section_id=?", (sid,))
            for pos, cid in enumerate(chosen, start=1):
                conn.execute("INSERT INTO home_section_items VALUES(?,?,?)", (sid, cid, pos))
            flash("Itens da seção salvos.", "success")
            return redirect(url_for("admin.home_manager"))
        selected = [r[0] for r in conn.execute("SELECT content_id FROM home_section_items WHERE section_id=? ORDER BY position", (sid,))]
    return render_template("admin/section_items.html", section=section, items=items, selected=selected)


# ------------------------------------------------------------------ banners
def _banner_data(existing=None):
    existing = existing or {}
    form, errors = request.form, []
    data = {"kind": form.get("kind", "promo") if form.get("kind") in {"hero", "promo"} else "promo",
            "title": form.get("title", "").strip()[:80], "subtitle": form.get("subtitle", "").strip()[:200],
            "active": 1 if form.get("active") else 0}
    if len(data["title"]) < 2:
        errors.append("Informe o título do banner (mínimo 2 caracteres).")
    data["link_url"], ok = clean_url(form.get("link_url"), allow_local=False)
    if form.get("link_url", "").strip().startswith("/") and ".." not in form["link_url"] and not form["link_url"].startswith("//"):
        data["link_url"], ok = form["link_url"].strip(), True
    if not ok:
        errors.append("Link: use um caminho do site (ex.: /filmes) ou um endereço http(s).")
    cid = form.get("content_id", type=int)
    data["content_id"] = cid if cid and cat.find_item(cid, include_hidden=True) else None
    uploaded, problem = save_image(request.files.get("image_file"), "Imagem")
    if problem:
        errors.append(problem)
    typed, ok2 = clean_url(form.get("image_url"))
    if not ok2:
        errors.append("Imagem: informe um endereço http(s) válido.")
    data["image_url"] = uploaded or (typed if form.get("image_url") is not None else existing.get("image_url", ""))
    return data, errors


@bp.post("/home/banners")
@admin_required("content")
def banner_create():
    data, errors = _banner_data()
    if errors:
        remove_upload(data["image_url"] if data["image_url"].startswith("/static/uploads/") else "")
        for e in errors:
            flash(e, "error")
        return redirect(url_for("admin.home_manager") + "#banners")
    with db() as conn:
        pos = conn.execute("SELECT COALESCE(MAX(position),0)+10 FROM banners").fetchone()[0]
        bid = conn.execute("""INSERT INTO banners(kind,title,subtitle,image_url,link_url,content_id,position,active,created_at)
                              VALUES(:kind,:title,:subtitle,:image_url,:link_url,:content_id,:position,:active,:created_at)""",
                           {**data, "position": pos, "created_at": utcnow()}).lastrowid
    log_action("criar banner", f"banner:{bid}", data["title"])
    flash("Banner criado.", "success")
    return redirect(url_for("admin.home_manager") + "#banners")


@bp.post("/home/banners/<int:bid>/editar")
@admin_required("content")
def banner_edit(bid):
    with db() as conn:
        existing = conn.execute("SELECT * FROM banners WHERE id=?", (bid,)).fetchone() or abort(404)
    data, errors = _banner_data(dict(existing))
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        with db() as conn:
            conn.execute("""UPDATE banners SET kind=:kind,title=:title,subtitle=:subtitle,image_url=:image_url,link_url=:link_url,
                            content_id=:content_id,active=:active WHERE id=:id""", {**data, "id": bid})
        if existing["image_url"] != data["image_url"]:
            remove_upload(existing["image_url"])
        flash("Banner atualizado.", "success")
    return redirect(url_for("admin.home_manager") + "#banners")


@bp.post("/home/banners/<int:bid>/mover/<direction>")
@admin_required("content")
def banner_move(bid, direction):
    move("banners", bid, direction)
    return redirect(url_for("admin.home_manager") + "#banners")


@bp.post("/home/banners/<int:bid>/excluir")
@admin_required("content")
def banner_delete(bid):
    with db() as conn:
        row = conn.execute("SELECT image_url,title FROM banners WHERE id=?", (bid,)).fetchone() or abort(404)
        conn.execute("DELETE FROM banners WHERE id=?", (bid,))
    remove_upload(row["image_url"])
    log_action("excluir banner", f"banner:{bid}", row["title"])
    flash("Banner removido.", "success")
    return redirect(url_for("admin.home_manager") + "#banners")
