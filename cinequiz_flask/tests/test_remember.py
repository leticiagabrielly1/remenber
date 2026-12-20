"""Testes automatizados do Remember Streaming.  Rode com:  python -m unittest discover -s tests -v"""
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["ADMIN_EMAIL"] = "admin@gmail.com"
from werkzeug.security import generate_password_hash  # noqa: E402

os.environ["ADMIN_PASSWORD_HASH"] = generate_password_hash("SenhaForte123")
os.environ["SECRET_KEY"] = "teste"
os.environ.pop("SMTP_HOST", None)

from remember import create_app  # noqa: E402
from remember.security import clear_failures  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
DEMO_MP4 = ROOT / "media" / "demo" / "ep1_480p.mp4"


def player_config(html):
    """Extrai o JSON de configuração que o servidor entrega ao player (atributo data-config)."""
    m = re.search(r"data-config='(.*?)'>", html, re.S)
    assert m, "página sem player"
    return json.loads(m.group(1))


class Base(unittest.TestCase):
    use_demo_media = False      # True: usa media/demo do projeto (arquivos reais de teste) em vez de uma pasta vazia

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        media = str(ROOT / "media") if self.use_demo_media else os.path.join(self.tmp, "media")
        self.app = create_app({"DB_PATH": os.path.join(self.tmp, "t.db"), "UPLOAD_DIR": os.path.join(self.tmp, "up"),
                               "MEDIA_DIR": media, "BACKUP_DIR": os.path.join(self.tmp, "bk"),
                               "TESTING": True, "MAX_VIDEO_BYTES": 2 * 1024 * 1024})
        clear_failures()
        self.c = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sql(self, q, *a):
        conn = sqlite3.connect(self.app.config["DB_PATH"])
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(q, a).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def tok(self, client=None):
        client = client or self.c
        client.get("/entrar")
        with client.session_transaction() as s:
            return s["csrf_token"]

    def signup(self, name="Ana Silva", email="ana@x.com", client=None, pw="senha1234"):
        client = client or self.c
        t = self.tok(client)
        r = client.post("/cadastro", data={"csrf_token": t, "name": name, "email": email, "password": pw, "password2": pw})
        assert r.status_code == 302, r.status_code
        return self.tok(client)

    def pick_profile(self, client=None, pid=None):
        client = client or self.c
        t = self.tok(client)
        if pid is None:
            pid = self.sql("SELECT id FROM profiles ORDER BY id")[0]["id"]
        r = client.post(f"/perfis/{pid}/selecionar", data={"csrf_token": t})
        assert r.status_code == 302
        return t

    def user(self, name="Ana Silva", email="ana@x.com", client=None):
        self.signup(name, email, client)
        return self.pick_profile(client, self.sql("SELECT id FROM profiles WHERE user_id=(SELECT id FROM users WHERE email=?)", email)[0]["id"])

    def admin(self, client=None):
        client = client or self.c
        t = self.tok(client)
        r = client.post("/admin/login", data={"csrf_token": t, "email": "admin@gmail.com", "password": "SenhaForte123"})
        self.assertEqual(r.status_code, 302)
        return self.tok(client)

    def new_movie(self, t, title="Filme Teste", **extra):
        data = {"csrf_token": t, "title": title, "year": "2024", "genre": "Drama", "age": "Livre", "rating": "7.5",
                "description": "Uma sinopse com mais de dez caracteres.", "director": "Diretora Exemplo", "cast_list": "Ator Um, Atriz Dois",
                "action": "publish", **extra}
        r = self.c.post("/admin/filmes/novo", data=data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302, r.data[:300])
        return self.sql("SELECT id FROM movies WHERE title=?", title)[0]["id"]


class Migrations(Base):
    def test_fresh_database_is_seeded(self):
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM movies WHERE legacy_id IS NOT NULL")[0]["c"], 32)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM schema_migrations")[0]["c"], 3)
        self.assertGreaterEqual(self.sql("SELECT COUNT(*) c FROM home_sections")[0]["c"], 8)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM series")[0]["c"], 1)

    def test_legacy_database_is_preserved_and_migrated_per_profile(self):
        """Banco criado pelo Remember ORIGINAL: usuários, favoritos, histórico e notas viram dados do perfil padrão."""
        path = os.path.join(self.tmp, "legacy.db")
        conn = sqlite3.connect(path)
        conn.executescript("""
            CREATE TABLE movies (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, year INTEGER NOT NULL, genre TEXT NOT NULL,
              age TEXT NOT NULL DEFAULT 'Livre', rating REAL NOT NULL DEFAULT 0, trailer TEXT NOT NULL DEFAULT '', description TEXT NOT NULL,
              poster_url TEXT NOT NULL DEFAULT '', video_url TEXT NOT NULL DEFAULT '', published INTEGER NOT NULL DEFAULT 1,
              featured INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
            CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
              password_hash TEXT NOT NULL, remember INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
            CREATE TABLE favorites (user_id INTEGER NOT NULL, movie_id INTEGER NOT NULL, PRIMARY KEY (user_id, movie_id));
            CREATE TABLE watch_history (user_id INTEGER NOT NULL, content_id INTEGER NOT NULL, episode_id INTEGER, watched_at TEXT NOT NULL, PRIMARY KEY (user_id, content_id));
            CREATE TABLE ratings (user_id INTEGER NOT NULL, content_id INTEGER NOT NULL, value INTEGER NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (user_id, content_id));
            INSERT INTO movies(title,year,genre,description,video_url,created_at) VALUES('Meu Filme Antigo',2020,'Drama','Cadastrado pelo admin antigo.','https://ex.com/v.mp4','2025-01-01');
            INSERT INTO users(name,email,password_hash,created_at) VALUES('Beto Antigo','beto@x.com','x','2025-01-02');
            INSERT INTO favorites VALUES(1,2),(1,10001);      -- demo "A Origem" e o filme do admin
            INSERT INTO watch_history VALUES(1,3,NULL,'2025-02-01T10:00:00');
            INSERT INTO ratings VALUES(1,2,9,'2025-02-02');
        """)
        conn.commit()
        conn.close()
        app = create_app({"DB_PATH": path, "BACKUP_DIR": os.path.join(self.tmp, "bk2"), "UPLOAD_DIR": self.tmp, "MEDIA_DIR": self.tmp, "TESTING": True})
        self.assertTrue(list(Path(self.tmp, "bk2").glob("remember-*pre-migracao.db")), "backup automático antes da migração")
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        self.assertEqual(conn.execute("SELECT title FROM movies WHERE id=1").fetchone()[0], "Meu Filme Antigo")
        origin = conn.execute("SELECT id FROM movies WHERE legacy_id=2").fetchone()[0] + 10000
        prof = conn.execute("SELECT id,name FROM profiles WHERE user_id=1").fetchone()
        self.assertEqual(prof["name"], "Beto")
        self.assertEqual({r[0] for r in conn.execute("SELECT content_id FROM my_list WHERE profile_id=?", (prof["id"],))}, {origin, 10001})
        self.assertEqual(conn.execute("SELECT content_id FROM history WHERE profile_id=?", (prof["id"],)).fetchone()[0],
                         conn.execute("SELECT id FROM movies WHERE legacy_id=3").fetchone()[0] + 10000)
        self.assertEqual(conn.execute("SELECT content_id,value FROM profile_ratings WHERE profile_id=?", (prof["id"],)).fetchone()[:], (origin, 9))
        self.assertEqual(conn.execute("SELECT url,format FROM videos WHERE owner_kind='movie' AND owner_id=1").fetchone()[:], ("https://ex.com/v.mp4", "mp4"))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM favorites").fetchone()[0], 2, "tabelas antigas intactas")
        conn.close()
        create_app({"DB_PATH": path, "BACKUP_DIR": os.path.join(self.tmp, "bk2"), "UPLOAD_DIR": self.tmp, "MEDIA_DIR": self.tmp})   # idempotente
        conn = sqlite3.connect(path)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0], 33)
        conn.close()


class Public(Base):
    def test_public_pages_render(self):
        for url in ["/", "/catalogo", "/filmes", "/series", "/animacoes", "/documentarios", "/quiz", "/sala/geral", "/acessibilidade",
                    "/entrar", "/cadastro", "/recuperar", "/recuperar/confirmar", "/admin/login", "/filme/10002", "/serie/1", "/categoria/drama"]:
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.get("/filme/99999").status_code, 404)
        self.assertEqual(self.c.get("/serie/999").status_code, 404)

    def test_old_modal_links_redirect(self):
        self.assertIn("/entrar", self.c.get("/?modal=login").location)
        self.assertIn("/cadastro", self.c.get("/?modal=register").location)

    def test_page_opens_even_when_external_sites_are_unreachable(self):
        """Sem internet (ou com o Google bloqueado) o site tem de abrir: as fontes não podem travar a página
        e a tela de abertura precisa sumir sozinha mesmo que o JavaScript falhe."""
        def text(url):
            with self.c.get(url) as r:                # fecha o arquivo estático aberto pela resposta
                return r.get_data(as_text=True)
        css, js, html = text("/static/css/style.css"), text("/static/js/app.js"), text("/")
        self.assertNotIn("@import", css)              # um @import externo deixa a página em branco até o servidor de fontes responder
        self.assertIn("splashFailsafe", css)          # rede de segurança em CSS para a tela de abertura
        self.assertIn("media=\"print\" onload=\"this.media='all'\"", html)    # fontes carregam em segundo plano
        head = re.sub(r"<noscript>.*?</noscript>", "", html.split("</head>", 1)[0], flags=re.S)
        blocking = [m for m in re.findall(r"<link[^>]*rel=\"stylesheet\"[^>]*>", head) if "https://" in m and 'media="print"' not in m]
        self.assertEqual(blocking, [])                # nenhum CSS externo bloqueante no <head>
        self.assertIn("try { seen = !!sessionStorage.getItem('rememberSeen')", js)   # armazenamento bloqueado não derruba o site

    def test_search_by_actor_director_genre_keyword_and_accents(self):
        t = self.admin()
        self.new_movie(t, "Aventura Marinha", director="Clara Nunez", cast_list="Zelda Ventura, Otto Lima",
                       description="Uma jornada pelo oceano em busca de um tesouro perdido.")
        self.assertIn("Aventura Marinha", self.c.get("/busca?q=zelda").get_data(as_text=True))          # ator
        self.assertIn("Aventura Marinha", self.c.get("/busca?q=clara+nunez").get_data(as_text=True))    # diretor
        self.assertIn("Aventura Marinha", self.c.get("/busca?q=tesouro").get_data(as_text=True))        # palavra-chave
        self.assertIn("Aventura Marinha", self.c.get("/busca?q=AVENTURA+marinha").get_data(as_text=True))
        self.assertNotIn("Aventura Marinha", self.c.get("/busca?q=zzzinexistente").get_data(as_text=True))
        self.assertIn("A Origem", self.c.get("/busca?q=ficcao+cientifica").get_data(as_text=True))      # gênero sem acento
        r = self.c.get("/api/busca?q=origem").get_json()
        self.assertTrue(any(x["title"] == "A Origem" for x in r["results"]))

    def test_demo_movies_have_director_cast_and_duration(self):
        rows = self.sql("SELECT director, cast_list, duration FROM movies WHERE legacy_id IS NOT NULL")
        self.assertEqual(len(rows), 32)
        self.assertTrue(all(r["director"] and r["cast_list"] and r["duration"] for r in rows))
        html = self.c.get("/busca?q=nolan").get_data(as_text=True)      # diretor vindo dos dados de demonstração
        self.assertIn("A Origem", html)
        self.assertIn("Interestelar", html)

    def test_filters_and_sorting(self):
        html = self.c.get("/catalogo?genero=Comédia&ano=2014&nota=8").get_data(as_text=True)
        self.assertIn("O Grande Hotel Budapeste", html)
        self.assertNotIn("Interestelar", html)
        self.assertIn("1 TÍTULO", self.c.get("/series").get_data(as_text=True).replace("\n", ""))
        self.assertEqual(self.c.get("/catalogo?ordem=popularidade").status_code, 200)

    def test_sql_injection_attempts_are_harmless(self):
        for q in ["' OR 1=1 --", "'; DROP TABLE movies; --", '" UNION SELECT * FROM users --']:
            self.assertEqual(self.c.get("/busca", query_string={"q": q}).status_code, 200)
            self.assertEqual(self.c.get("/catalogo", query_string={"genero": q, "ano": q}).status_code, 200)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM movies")[0]["c"], 32)

    def test_drafts_and_availability_window_hidden_from_public(self):
        t = self.admin()
        mid = self.new_movie(t, "Rascunho Secreto", action="draft")
        self.assertEqual(self.c.get(f"/filme/{mid + 10000}").status_code, 200)   # admin pré-visualiza
        anon = self.app.test_client()
        self.assertEqual(anon.get(f"/filme/{mid + 10000}").status_code, 404)
        self.assertNotIn("Rascunho Secreto", anon.get("/catalogo").get_data(as_text=True))
        mid2 = self.new_movie(t, "Estreia Futura", available_from="2999-01-01")
        self.assertEqual(anon.get(f"/filme/{mid2 + 10000}").status_code, 404)
        mid3 = self.new_movie(t, "Saiu Do Ar", available_until="2000-01-01")
        self.assertEqual(anon.get(f"/filme/{mid3 + 10000}").status_code, 404)

    def test_xss_is_escaped(self):
        t = self.admin()
        self.new_movie(t, "<script>alert(1)</script>")
        self.assertNotIn("<script>alert(1)</script>", self.c.get("/catalogo").get_data(as_text=True))

    def test_quiz_hides_answers_and_scores_on_server(self):
        self.assertNotIn('"answer"', self.c.get("/quiz").get_data(as_text=True))
        t = self.tok()
        r = self.c.post("/quiz/resultado", json={"answers": [0, 0, 0, 0, 0]}, headers={"X-CSRF-Token": t})
        self.assertTrue(r.get_json()["ok"])


class Auth(Base):
    def test_register_validation(self):
        t = self.tok()
        bad = [("A", "a@x.com", "senha1234"), ("Ana", "sem-arroba", "senha1234"), ("Ana", "a@x.com", "curta1"), ("Ana", "a@x.com", "somenteletras"), ("Ana", "a@x", "senha1234")]
        for n, e, p in bad:
            r = self.c.post("/cadastro", data={"csrf_token": t, "name": n, "email": e, "password": p, "password2": p})
            self.assertEqual(r.status_code, 422, (n, e, p))
        r = self.c.post("/cadastro", data={"csrf_token": t, "name": "Ana", "email": "a@x.com", "password": "senha1234", "password2": "outra1234"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM users")[0]["c"], 0)

    def test_register_creates_hashed_user_default_profile_and_verification(self):
        self.signup()
        u = self.sql("SELECT * FROM users")[0]
        self.assertTrue(u["password_hash"].startswith(("pbkdf2:", "scrypt:")))
        self.assertNotIn("senha1234", u["password_hash"])
        self.assertEqual(self.sql("SELECT name FROM profiles")[0]["name"], "Ana")
        self.assertEqual(u["email_verified"], 0)
        self.assertEqual(self.c.get(f"/verificar-email/{u['verify_token']}").status_code, 302)
        self.assertEqual(self.sql("SELECT email_verified v FROM users")[0]["v"], 1)
        self.c.get("/verificar-email/invalido")   # não quebra

    def test_duplicate_email_and_login_logout(self):
        self.signup()
        c2 = self.app.test_client()
        t = self.tok(c2)
        self.assertEqual(c2.post("/cadastro", data={"csrf_token": t, "name": "Outra", "email": "ANA@x.com", "password": "senha1234", "password2": "senha1234"}).status_code, 409)
        self.assertEqual(c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "errada123"}).status_code, 401)
        r = c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "senha1234"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(c2.get("/perfis").status_code, 200)
        self.assertEqual(c2.post("/sair", data={"csrf_token": t}).status_code, 400)      # token da sessão anterior não vale mais
        self.assertEqual(c2.get("/perfis").status_code, 200)
        c2.post("/sair", data={"csrf_token": self.tok(c2)})
        self.assertEqual(c2.get("/perfis").status_code, 302)

    def test_login_rate_limit(self):
        self.signup()
        c2 = self.app.test_client()
        t = self.tok(c2)
        for _ in range(5):
            c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "x"})
        self.assertEqual(c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "senha1234"}).status_code, 429)

    def test_change_password(self):
        self.user()
        t = self.tok()
        post = lambda cur, new, new2: self.c.post("/conta/senha", data={"csrf_token": t, "current_password": cur, "new_password": new, "new_password2": new2})
        post("errada", "novasenha1", "novasenha1")
        post("senha1234", "curta", "curta")
        post("senha1234", "novasenha1", "diferente1")
        c2 = self.app.test_client()
        t2 = self.tok(c2)
        self.assertEqual(c2.post("/entrar", data={"csrf_token": t2, "email": "ana@x.com", "password": "senha1234"}).status_code, 302)
        post("senha1234", "novasenha1", "novasenha1")
        c3 = self.app.test_client()
        t3 = self.tok(c3)
        self.assertEqual(c3.post("/entrar", data={"csrf_token": t3, "email": "ana@x.com", "password": "senha1234"}).status_code, 401)
        self.assertEqual(c3.post("/entrar", data={"csrf_token": t3, "email": "ana@x.com", "password": "novasenha1"}).status_code, 302)

    def test_password_reset_flow(self):
        self.signup()
        c2 = self.app.test_client()
        t = self.tok(c2)
        with self.assertLogs(self.app.logger, "INFO") as log:
            c2.post("/recuperar", data={"csrf_token": t, "email": "ana@x.com"})
        code = re.search(r"código de recuperação é (\d{6})", "\n".join(log.output)).group(1)
        r = c2.post("/recuperar/confirmar", data={"csrf_token": t, "code": "000000", "password": "outrasenha1"})
        self.assertIn("/recuperar/confirmar", r.location)
        r = c2.post("/recuperar/confirmar", data={"csrf_token": t, "code": code, "password": "outrasenha1"})
        self.assertIn("/entrar", r.location)
        self.assertEqual(c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "outrasenha1"}).status_code, 302)
        # e-mail inexistente: mesma resposta, nenhum código gerado
        c2.post("/recuperar", data={"csrf_token": t, "email": "ninguem@x.com"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM reset_codes")[0]["c"], 0)

    def test_blocked_user_cannot_login_or_keep_session(self):
        self.user()
        uid = self.sql("SELECT id FROM users")[0]["id"]
        self.sql("UPDATE users SET active=0 WHERE id=?", uid)
        self.assertEqual(self.c.get("/perfis").status_code, 302)    # sessão deixa de valer
        c2 = self.app.test_client()
        t = self.tok(c2)
        self.assertEqual(c2.post("/entrar", data={"csrf_token": t, "email": "ana@x.com", "password": "senha1234"}).status_code, 403)

    def test_private_routes_require_login_and_profile(self):
        for url in ["/minha-lista", "/curtidos", "/historico", "/perfis", "/conta", "/assistir/filme/10002"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/entrar", r.location)
        self.signup()   # logado, mas sem perfil escolhido
        for url in ["/minha-lista", "/historico", "/assistir/filme/10002"]:
            self.assertIn("/perfis", self.c.get(url).location, url)

    def test_csrf_required_on_every_post(self):
        self.signup()
        for url in ["/cadastro", "/entrar", "/lista/10002", "/curtir/10002", "/api/progresso", "/perfis/novo", "/historico/limpar", "/conta/senha", "/admin/login"]:
            self.assertEqual(self.c.post(url, data={}).status_code, 400, url)


class Profiles(Base):
    def test_up_to_five_profiles_crud_and_isolation(self):
        t = self.user()
        for i in range(4):
            r = self.c.post("/perfis/novo", data={"csrf_token": t, "name": f"P{i}", "avatar": "raposa"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM profiles")[0]["c"], 5)
        self.c.post("/perfis/novo", data={"csrf_token": t, "name": "Sexto", "avatar": "gato"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM profiles")[0]["c"], 5)
        pid = self.sql("SELECT id FROM profiles WHERE name='P0'")[0]["id"]
        self.c.post(f"/perfis/{pid}/editar", data={"csrf_token": t, "name": "Novo Nome", "avatar": "dragao", "is_kid": "1"})
        p = self.sql("SELECT * FROM profiles WHERE id=?", pid)[0]
        self.assertEqual((p["name"], p["avatar"], p["is_kid"]), ("Novo Nome", "dragao", 1))
        self.c.post(f"/perfis/{pid}/editar", data={"csrf_token": t, "name": "", "avatar": "inexistente"})
        self.assertEqual(self.sql("SELECT name FROM profiles WHERE id=?", pid)[0]["name"], "Novo Nome")
        self.c.post(f"/perfis/{pid}/excluir", data={"csrf_token": t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM profiles")[0]["c"], 4)

    def test_cannot_delete_last_profile_or_touch_other_accounts(self):
        t = self.user()
        only = self.sql("SELECT id FROM profiles")[0]["id"]
        self.c.post(f"/perfis/{only}/excluir", data={"csrf_token": t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM profiles")[0]["c"], 1)
        c2 = self.app.test_client()
        t2 = self.user("Bia", "bia@x.com", c2)
        self.c.post(f"/perfis/{self.sql('SELECT id FROM profiles WHERE name=?', 'Bia')[0]['id']}/excluir", data={"csrf_token": t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM profiles")[0]["c"], 2)
        self.c.post(f"/perfis/{self.sql('SELECT id FROM profiles WHERE name=?', 'Bia')[0]['id']}/selecionar", data={"csrf_token": t})
        with self.c.session_transaction() as s:
            self.assertEqual(s["profile_id"], only)        # continua no próprio perfil
        self.c.post(f"/perfis/{self.sql('SELECT id FROM profiles WHERE name=?', 'Bia')[0]['id']}/editar", data={"csrf_token": t, "name": "Hack", "avatar": "gato"})
        self.assertEqual(self.sql("SELECT name FROM profiles WHERE user_id=2")[0]["name"], "Bia")

    def test_data_is_independent_per_profile(self):
        t = self.user()
        self.c.post("/perfis/novo", data={"csrf_token": t, "name": "Segundo", "avatar": "gato"})
        p1, p2 = [r["id"] for r in self.sql("SELECT id FROM profiles ORDER BY id")]
        self.c.post("/lista/10002", data={"csrf_token": t})
        self.c.post("/curtir/10003", data={"csrf_token": t})
        self.c.post("/avaliar/10002", data={"csrf_token": t, "rating": "9"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM my_list WHERE profile_id=?", p1)[0]["c"], 1)
        self.c.get("/perfis/trocar")
        self.c.post(f"/perfis/{p2}/selecionar", data={"csrf_token": t})
        self.assertNotIn("Interestelar", self.c.get("/curtidos").get_data(as_text=True))
        self.assertNotIn("A Origem", self.c.get("/minha-lista").get_data(as_text=True))
        self.assertIsNone(self.sql("SELECT * FROM profile_ratings WHERE profile_id=?", p2) or None)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM likes WHERE profile_id=?", p2)[0]["c"], 0)

    def test_kids_profile_filters_catalog_and_blocks_chat(self):
        t = self.user()
        self.c.post("/perfis/novo", data={"csrf_token": t, "name": "Kids", "avatar": "panda", "is_kid": "1"})
        kid = self.sql("SELECT id FROM profiles WHERE is_kid=1")[0]["id"]
        self.c.get("/perfis/trocar")
        self.c.post(f"/perfis/{kid}/selecionar", data={"csrf_token": t})
        self.assertNotEqual(self.c.get("/filme/10001").status_code, 200)       # Django Livre: 16 anos
        self.assertNotIn("Django Livre", self.c.get("/catalogo").get_data(as_text=True))
        self.assertIn("Divertida Mente", self.c.get("/catalogo").get_data(as_text=True))   # Livre
        self.assertEqual(self.c.get("/assistir/filme/10001").status_code, 404)
        r = self.c.post("/sala/geral/mensagem", data={"message": "oi"}, headers={"X-CSRF-Token": t, "X-Requested-With": "x"})
        self.assertEqual(r.status_code, 403)

    def test_delete_profile_cascades_its_data(self):
        t = self.user()
        self.c.post("/perfis/novo", data={"csrf_token": t, "name": "Temp", "avatar": "gato"})
        pid = self.sql("SELECT id FROM profiles WHERE name='Temp'")[0]["id"]
        self.c.get("/perfis/trocar")
        self.c.post(f"/perfis/{pid}/selecionar", data={"csrf_token": t})
        self.c.post("/lista/10002", data={"csrf_token": t})
        self.c.post(f"/perfis/{pid}/excluir", data={"csrf_token": t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM my_list WHERE profile_id=?", pid)[0]["c"], 0)


class Library(Base):
    def test_list_like_rate_history(self):
        t = self.user()
        r = self.c.post("/lista/10002", data={"csrf_token": t}, headers={"X-Requested-With": "x"})
        self.assertTrue(r.get_json()["active"])
        self.assertIn("A Origem", self.c.get("/minha-lista").get_data(as_text=True))
        self.assertIn("Aplicar" if False else "A Origem", self.c.get("/minha-lista?tipo=filme").get_data(as_text=True))
        self.assertNotIn("A Origem", self.c.get("/minha-lista?tipo=serie").get_data(as_text=True))
        self.assertFalse(self.c.post("/favorito/10002", data={"csrf_token": t}).get_json()["active"])   # rota antiga alterna
        self.assertTrue(self.c.post("/curtir/10002", data={"csrf_token": t}).get_json()["active"])
        self.assertIn("A Origem", self.c.get("/curtidos").get_data(as_text=True))
        r = self.c.post("/avaliar/10002", data={"csrf_token": t, "rating": "8"}).get_json()
        self.assertEqual(r["rating"], 8.0)
        self.assertEqual(self.c.post("/avaliar/10002", data={"csrf_token": t, "rating": "11"}).status_code, 400)
        self.assertEqual(self.c.post("/lista/999999", data={"csrf_token": t}).status_code, 404)

    def test_progress_history_continue_watching_remove_clear(self):
        t = self.user()
        f = lambda **k: {"csrf_token": t, **{a: str(b) for a, b in k.items()}}
        self.assertEqual(self.c.post("/api/progresso", data=f(content_id=20001, episode_id=1, position=40, duration=100)).status_code, 200)
        self.assertEqual(self.c.post("/api/progresso", data=f(content_id=20001, episode_id=999, position=40, duration=100)).status_code, 400)
        self.assertEqual(self.c.post("/api/progresso", data=f(content_id=5, episode_id=0, position=40, duration=100)).status_code, 400)
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn("Continuar assistindo", html)
        self.assertIn("T1:E1", html)
        page = self.c.get("/historico").get_data(as_text=True)
        self.assertIn("A Estação", page)
        self.assertIn("40% assistido", page)
        # concluído -> o continuar assistindo aponta para o próximo episódio
        self.c.post("/api/progresso", data=f(content_id=20001, episode_id=1, position=99, duration=100))
        self.assertIn("T1:E2", self.c.get("/").get_data(as_text=True))
        # abriu o E2 e saiu em seguida (<5 s): o "continuar" segue oferecendo o E2 (o concluído anterior manda)
        self.c.post("/api/progresso", data=f(content_id=20001, episode_id=2, position=1.3, duration=24))
        self.assertIn("T1:E2", self.c.get("/").get_data(as_text=True))
        self.c.post("/api/progresso", data=f(content_id=20001, episode_id=2, position=24, duration=24))   # E2 concluído -> próximo é T2:E1
        self.assertIn("T2:E1", self.c.get("/").get_data(as_text=True))
        self.c.post("/api/progresso", data=f(content_id=20001, episode_id=3, position=24, duration=24))   # último episódio concluído -> série some
        self.assertNotIn("Continuar assistindo", self.c.get("/").get_data(as_text=True))
        self.c.post("/historico/20001/remover", data={"csrf_token": t})
        self.assertNotIn("A Estação", self.c.get("/historico").get_data(as_text=True))
        self.c.post("/api/progresso", data=f(content_id=20001, episode_id=1, position=40, duration=100))
        self.c.post("/historico/limpar", data={"csrf_token": t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM history")[0]["c"], 0)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM playback_progress")[0]["c"], 0)


class Recommendations(Base):
    def test_recommendations_follow_taste_and_are_per_profile(self):
        t = self.user()
        for cid in (10002, 10003):    # duas ficções científicas curtidas
            self.c.post("/curtir/%d" % cid, data={"csrf_token": t})
        self.c.post("/avaliar/10002", data={"csrf_token": t, "rating": "10"})
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn("Recomendados para você", html)
        pid = self.sql("SELECT id FROM profiles")[0]["id"]
        recs = self.sql("SELECT content_id, reason FROM recommendations WHERE profile_id=? ORDER BY score DESC", pid)
        self.assertTrue(recs)
        self.assertNotIn(10002, [r["content_id"] for r in recs])
        top = [r for r in recs if r["reason"].startswith("Porque você gostou")]
        self.assertTrue(top)
        genres = {self.sql("SELECT genre FROM movies WHERE id=?", r["content_id"] - 10000)[0]["genre"] for r in recs[:3] if r["content_id"] < 20000}
        self.assertIn("Ficção científica", genres)
        # outro perfil, sem histórico, não herda as recomendações
        self.c.post("/perfis/novo", data={"csrf_token": t, "name": "Outro", "avatar": "gato"})
        p2 = self.sql("SELECT id FROM profiles WHERE name='Outro'")[0]["id"]
        self.c.get("/perfis/trocar")
        self.c.post(f"/perfis/{p2}/selecionar", data={"csrf_token": t})
        self.c.get("/")
        self.assertNotEqual([r["content_id"] for r in self.sql("SELECT content_id FROM recommendations WHERE profile_id=? ORDER BY score DESC", p2)][:5],
                            [r["content_id"] for r in recs][:5])


class Player(Base):
    use_demo_media = True

    def setUp(self):
        super().setUp()
        self.t = self.admin()
        self.mid = self.new_movie(self.t, "Filme Com Vídeo")
        self.cid = self.mid + 10000

    def add_video(self, **kw):
        data = {"csrf_token": self.t, "quality": "720p", "format": "mp4", "audio_lang": "pt-BR", "audio_type": "original", **kw}
        return self.c.post(f"/admin/midia/movie/{self.mid}/video", data=data, content_type="multipart/form-data")

    def test_only_registered_qualities_are_offered(self):
        self.add_video(url="https://cdn.exemplo.com/f720.mp4")
        self.add_video(url="https://cdn.exemplo.com/f1080.mp4", quality="1080p")
        self.add_video(url="https://cdn.exemplo.com/f4k.mp4", quality="4K")
        cu = self.app.test_client()
        self.user(client=cu)
        qualities = [s["quality"] for s in player_config(cu.get(f"/assistir/filme/{self.cid}").get_data(as_text=True))["sources"]]
        self.assertEqual(sorted(qualities), ["1080p", "4K", "720p"])        # nada de 480p/1440p inventados
        self.assertNotIn("480p", qualities)

    def test_no_video_shows_unavailable_honestly(self):
        cu = self.app.test_client()
        self.user(client=cu)
        html = cu.get(f"/assistir/filme/{self.cid}").get_data(as_text=True)
        self.assertIn("Reprodução ainda não disponível", html)
        self.assertIn("Vídeo ainda não disponível", cu.get(f"/filme/{self.cid}").get_data(as_text=True))

    def test_resume_progress_and_views(self):
        self.add_video(url="https://cdn.exemplo.com/f720.mp4")
        cu = self.app.test_client()
        tu = self.user(client=cu)
        self.assertEqual(cu.post("/api/visualizacao", data={"csrf_token": tu, "content_id": self.cid}).get_json()["counted"], True)
        self.assertEqual(cu.post("/api/visualizacao", data={"csrf_token": tu, "content_id": self.cid}).get_json()["counted"], False)   # dedup 5 min
        cu.post("/api/progresso", data={"csrf_token": tu, "content_id": self.cid, "position": "125.5", "duration": "600"})
        self.assertEqual(player_config(cu.get(f"/assistir/filme/{self.cid}").get_data(as_text=True))["resume"], 125.5)
        self.assertIn("Continuar (20%)", cu.get(f"/filme/{self.cid}").get_data(as_text=True))
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM views WHERE content_id=?", self.cid)[0]["c"], 1)
        cu.post("/api/progresso", data={"csrf_token": tu, "content_id": self.cid, "position": "598", "duration": "600"})
        self.assertEqual(self.sql("SELECT completed FROM playback_progress")[0]["completed"], 1)
        self.assertEqual(player_config(cu.get(f"/assistir/filme/{self.cid}").get_data(as_text=True))["resume"], 0)

    def test_series_next_previous_intro_and_unpublished_episode(self):
        cu = self.app.test_client()
        self.user(client=cu)
        cfg = player_config(cu.get("/assistir/serie/1/episodio/1").get_data(as_text=True))
        self.assertEqual(cfg["intro"], [2, 5])
        self.assertEqual(cfg["next"]["url"], "/assistir/serie/1/episodio/2")
        self.assertIsNone(cfg["prev"])
        self.assertEqual(sorted(s["quality"] for s in cfg["sources"]), ["480p", "720p"])
        cfg2 = player_config(cu.get("/assistir/serie/1/episodio/2").get_data(as_text=True))
        self.assertEqual(cfg2["prev"]["url"], "/assistir/serie/1/episodio/1")
        self.assertEqual(cfg2["sources"][0]["format"], "hls")
        self.c.post("/admin/episodios/2/publicar", data={"csrf_token": self.t})        # despublica E2
        self.assertEqual(cu.get("/assistir/serie/1/episodio/2").status_code, 404)
        nxt = player_config(cu.get("/assistir/serie/1/episodio/1").get_data(as_text=True))["next"]
        self.assertEqual((nxt["label"], nxt["playable"]), ("T2:E1", False))      # pula o E2 despublicado; T2:E1 ainda não tem vídeo (o player não autoplaya)
        self.assertEqual(self.c.get("/assistir/serie/1/episodio/2").status_code, 302)   # admin sem conta/perfil: pede login

    def test_media_endpoint_supports_range_and_hls(self):
        r = self.c.get("/midia/demo/ep1_480p.mp4", headers={"Range": "bytes=0-99"})
        self.assertEqual(r.status_code, 206)
        self.assertEqual(len(r.data), 100)
        self.assertEqual(r.headers["Content-Type"], "video/mp4")
        self.assertEqual(self.c.get("/midia/demo/hls/ep2.m3u8").headers["Content-Type"], "application/vnd.apple.mpegurl")
        self.assertEqual(self.c.get("/midia/../t.db").status_code, 404)
        self.assertEqual(self.c.get("/midia/demo/ep1_pt-BR.vtt").headers["Content-Type"].split(";")[0], "text/vtt")

    def test_demo_series_registers_only_files_that_really_exist(self):
        rows = self.sql("SELECT quality,format FROM videos WHERE owner_kind='episode' AND owner_id=1 ORDER BY quality")
        self.assertEqual([r["quality"] for r in rows], ["480p", "720p"])
        for v in self.sql("SELECT url FROM videos WHERE url LIKE '/midia/%'"):
            self.assertTrue((ROOT / "media" / v["url"][len("/midia/"):]).exists(), v["url"])
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM videos WHERE owner_kind='episode' AND owner_id=3")[0]["c"], 0)   # S2E1: sem vídeo, sem simulação
        # sem os arquivos (MEDIA_DIR vazio) nada é registrado
        empty = create_app({"DB_PATH": os.path.join(self.tmp, "e.db"), "MEDIA_DIR": os.path.join(self.tmp, "vazio"), "BACKUP_DIR": os.path.join(self.tmp, "bk3"), "UPLOAD_DIR": self.tmp})
        conn = sqlite3.connect(os.path.join(self.tmp, "e.db"))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0], 0)
        conn.close()


class AdminAccess(Base):
    def test_admin_requires_login_and_users_are_rejected(self):
        for url in ["/admin/", "/admin/conteudos", "/admin/usuarios", "/admin/configuracoes", "/admin/registros", "/admin/home", "/admin/categorias"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/admin/login", r.location)
        self.user()
        self.assertIn("/admin/login", self.c.get("/admin/").location)
        t = self.tok()
        self.assertIn("/admin/login", self.c.post("/admin/filmes/1/excluir", data={"csrf_token": t}).location)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM movies")[0]["c"], 32)

    def test_admin_login_wrong_password_and_lockout(self):
        t = self.tok()
        r = self.c.post("/admin/login", data={"csrf_token": t, "email": "admin@gmail.com", "password": "errada"})
        self.assertEqual(r.status_code, 401)
        for _ in range(5):
            self.c.post("/admin/login", data={"csrf_token": t, "email": "admin@gmail.com", "password": "errada"})
        r = self.c.post("/admin/login", data={"csrf_token": t, "email": "admin@gmail.com", "password": "SenhaForte123"})
        self.assertEqual(r.status_code, 429)

    def test_dashboard_numbers_and_charts(self):
        self.admin()
        html = self.c.get("/admin/").get_data(as_text=True)
        for label in ["Usuários", "Perfis", "Filmes", "Séries", "Episódios", "Visualizações", "Mais assistidos", "Mais curtidos", "Cadastros recentes", "chartData"]:
            self.assertIn(label, html)
        for url in ["/admin/dashboard", "/admin/estatisticas"]:      # /admin/estatisticas existia no projeto original
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertIn('href="/admin/dashboard"', html)               # o menu e os redirecionamentos usam o endereço novo
        self.assertNotIn('href="/admin/estatisticas"', html)

    def test_roles_editor_cannot_manage_users_or_settings(self):
        self.signup("Edu Editor", "edu@x.com")
        self.sql("UPDATE users SET role='editor' WHERE email='edu@x.com'")
        ce = self.app.test_client()
        t = self.tok(ce)
        self.assertEqual(ce.post("/admin/login", data={"csrf_token": t, "email": "edu@x.com", "password": "senha1234"}).status_code, 302)
        self.assertEqual(ce.get("/admin/conteudos").status_code, 200)
        for url in ["/admin/usuarios", "/admin/configuracoes", "/admin/registros"]:
            self.assertIn("/admin/", ce.get(url).location, url)
        self.assertEqual(ce.get("/admin/usuarios", follow_redirects=True).status_code, 200)
        self.sql("UPDATE users SET role='user' WHERE email='edu@x.com'")      # rebaixado: perde o acesso na hora
        self.assertIn("/admin/login", ce.get("/admin/conteudos").location)

    def test_admin_role_assignment_only_by_main_admin(self):
        self.signup("Zé", "ze@x.com")
        t = self.admin()
        uid = self.sql("SELECT id FROM users WHERE email='ze@x.com'")[0]["id"]
        self.c.post(f"/admin/usuarios/{uid}/papel", data={"csrf_token": t, "role": "admin"})
        self.assertEqual(self.sql("SELECT role FROM users WHERE id=?", uid)[0]["role"], "admin")
        self.c.post(f"/admin/usuarios/{uid}/papel", data={"csrf_token": t, "role": "superadmin"})
        self.assertEqual(self.sql("SELECT role FROM users WHERE id=?", uid)[0]["role"], "admin")
        cz = self.app.test_client()
        tz = self.tok(cz)
        cz.post("/admin/login", data={"csrf_token": tz, "email": "ze@x.com", "password": "senha1234"})
        self.assertEqual(cz.get("/admin/usuarios").status_code, 200)
        self.assertNotEqual(cz.post(f"/admin/usuarios/{uid}/papel", data={"csrf_token": tz, "role": "editor"}).status_code, 200)
        self.assertEqual(self.sql("SELECT role FROM users WHERE id=?", uid)[0]["role"], "admin")


class AdminContent(Base):
    def setUp(self):
        super().setUp()
        self.t = self.admin()

    def test_movie_crud_upload_validation_publish_feature_delete(self):
        r = self.c.post("/admin/filmes/novo", data={"csrf_token": self.t, "title": "x", "year": "1500", "genre": "", "description": "curta", "rating": "11"}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 422)
        for msg in ["título", "descrição", "gênero", "ano", "nota"]:
            self.assertIn(msg, r.get_data(as_text=True).lower())
        bad = self.c.post("/admin/filmes/novo", data={"csrf_token": self.t, "title": "Filme X", "year": "2020", "genre": "Drama", "description": "Descrição longa o bastante.",
                                                        "poster_url_file": (io.BytesIO(b"not an image"), "p.png")}, content_type="multipart/form-data")
        self.assertEqual(bad.status_code, 422)
        big = self.c.post("/admin/filmes/novo", data={"csrf_token": self.t, "title": "Filme X", "year": "2020", "genre": "Drama", "description": "Descrição longa o bastante.",
                                                        "poster_url_file": (io.BytesIO(PNG + b"0" * (4 * 1024 * 1024)), "p.png")}, content_type="multipart/form-data")
        self.assertEqual(big.status_code, 422)
        mid = self.new_movie(self.t, "Filme Bom", poster_url_file=(io.BytesIO(PNG), "p.png"), trailer="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        row = self.sql("SELECT * FROM movies WHERE id=?", mid)[0]
        self.assertTrue(row["poster_url"].startswith("/static/uploads/"))
        self.assertEqual(row["trailer"], "dQw4w9WgXcQ")
        poster = Path(self.app.config["UPLOAD_DIR"]) / row["poster_url"].rsplit("/", 1)[1]
        self.assertTrue(poster.exists())
        self.assertEqual(self.c.get(f"/filme/{mid + 10000}").status_code, 200)
        # rascunho / publicar / destacar
        self.c.post(f"/admin/conteudo/movie/{mid}/publicar", data={"csrf_token": self.t})
        self.assertEqual(self.sql("SELECT published p FROM movies WHERE id=?", mid)[0]["p"], 0)
        self.c.post(f"/admin/conteudo/movie/{mid}/publicar", data={"csrf_token": self.t})
        self.c.post(f"/admin/conteudo/movie/{mid}/destaque", data={"csrf_token": self.t})
        self.assertEqual(self.sql("SELECT featured f FROM movies WHERE id=?", mid)[0]["f"], 1)
        self.assertIn("Filme Bom", self.app.test_client().get("/").get_data(as_text=True))
        # editar com ação "draft"
        self.c.post(f"/admin/filmes/{mid}/editar", data={"csrf_token": self.t, "title": "Filme Editado", "year": "2021", "genre": "Ação", "description": "Descrição editada longa.", "action": "draft"}, content_type="multipart/form-data")
        e = self.sql("SELECT * FROM movies WHERE id=?", mid)[0]
        self.assertEqual((e["title"], e["published"], e["year"]), ("Filme Editado", 0, 2021))
        # excluir apaga arquivos e rastros
        cu = self.app.test_client()
        tu = self.user(client=cu)
        self.c.post(f"/admin/conteudo/movie/{mid}/publicar", data={"csrf_token": self.t})
        cu.post(f"/lista/{mid + 10000}", data={"csrf_token": tu})
        self.c.post(f"/admin/filmes/{mid}/excluir", data={"csrf_token": self.t})
        self.assertFalse(poster.exists())
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM my_list")[0]["c"], 0)
        self.assertEqual(self.c.get(f"/filme/{mid + 10000}").status_code, 404)

    def test_video_management_upload_url_hls_duplicates_and_subtitles(self):
        mid = self.new_movie(self.t)
        url = f"/admin/midia/movie/{mid}/video"
        ok = self.c.post(url, data={"csrf_token": self.t, "quality": "480p", "format": "mp4", "file": (io.BytesIO(MP4), "v.mp4"), "codec": "h264", "audio_lang": "pt-BR", "audio_type": "original"}, content_type="multipart/form-data")
        self.assertEqual(ok.status_code, 302)
        v = self.sql("SELECT * FROM videos")[0]
        self.assertTrue(v["url"].startswith("/midia/videos/"))
        self.assertTrue((Path(self.app.config["MEDIA_DIR"]) / "videos" / v["url"].rsplit("/", 1)[1]).exists())
        def post(**kw):
            self.c.post(url, data={"csrf_token": self.t, "quality": "720p", "format": "mp4", "audio_lang": "pt-BR", "audio_type": "original", **kw}, content_type="multipart/form-data")
            return self.sql("SELECT COUNT(*) c FROM videos")[0]["c"]
        self.assertEqual(post(file=(io.BytesIO(b"texto qualquer"), "v.mp4")), 1)                   # conteúdo inválido
        self.assertEqual(post(file=(io.BytesIO(MP4 + b"0" * (3 * 1024 * 1024)), "v.mp4")), 1)       # acima do limite configurado
        self.assertEqual(post(), 1)                                                                # sem arquivo nem URL
        self.assertEqual(post(url="javascript:alert(1)"), 1)
        self.assertEqual(post(url="https://cdn.ex.com/a.mp4", quality="999p"), 1)
        self.assertEqual(post(url="https://cdn.ex.com/a.mp4", format="hls"), 1)                    # HLS exige .m3u8
        self.assertEqual(post(url="https://cdn.ex.com/a.m3u8", format="mp4"), 1)
        self.assertEqual(post(url="https://cdn.ex.com/a.m3u8", format="hls", quality="1080p"), 2)
        self.assertEqual(post(url="https://cdn.ex.com/b.mp4", quality="480p"), 2)                  # duplicado (480p, pt-BR, original)
        self.assertEqual(post(url="https://cdn.ex.com/c.mp4", quality="480p", audio_lang="en", audio_type="dublado"), 3)
        # legendas
        sub = f"/admin/midia/movie/{mid}/legenda"
        self.c.post(sub, data={"csrf_token": self.t, "lang": "pt-BR", "label": "Português", "file": (io.BytesIO(b"1\n00:00:01,000 --> 00:00:02,000\nOla\n"), "a.srt")}, content_type="multipart/form-data")
        s = self.sql("SELECT * FROM subtitles")[0]
        text = (Path(self.app.config["MEDIA_DIR"]) / "subtitles" / s["url"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("WEBVTT"))
        self.assertIn("00:00:01.000 --> 00:00:02.000", text)
        self.c.post(sub, data={"csrf_token": self.t, "lang": "en", "file": (io.BytesIO(b"nada"), "a.txt")}, content_type="multipart/form-data")
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM subtitles")[0]["c"], 1)
        vid = self.sql("SELECT id,url FROM videos WHERE url LIKE '/midia/%'")[0]
        self.c.post(f"/admin/midia/video/{vid['id']}/excluir", data={"csrf_token": self.t})
        self.assertFalse((Path(self.app.config["MEDIA_DIR"]) / "videos" / vid["url"].rsplit("/", 1)[1]).exists())
        self.c.post(f"/admin/midia/legenda/{s['id']}/excluir", data={"csrf_token": self.t})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM subtitles")[0]["c"], 0)

    def test_video_upload_rejected_for_non_admin(self):
        mid = self.new_movie(self.t)
        c2 = self.app.test_client()
        t2 = self.tok(c2)
        r = c2.post(f"/admin/midia/movie/{mid}/video", data={"csrf_token": t2, "file": (io.BytesIO(MP4), "v.mp4")}, content_type="multipart/form-data")
        self.assertIn("/admin/login", r.location)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM videos")[0]["c"], 0)

    def test_series_season_episode_flow_ordering_publish_cascade(self):
        base = {"csrf_token": self.t}
        r = self.c.post("/admin/series/novo", data={**base, "title": "Nova Série", "year": "2025", "genre": "Drama", "description": "Descrição bem longa da série.", "action": "publish"}, content_type="multipart/form-data")
        sid = self.sql("SELECT id FROM series WHERE title='Nova Série'")[0]["id"]
        self.assertIn(f"/admin/series/{sid}", r.location)
        self.c.post(f"/admin/series/{sid}/temporadas", data={**base, "number": "1", "title": "Primeira"})
        self.c.post(f"/admin/series/{sid}/temporadas", data={**base, "number": "1"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM seasons WHERE series_id=?", sid)[0]["c"], 1)
        s1 = self.sql("SELECT id FROM seasons WHERE series_id=?", sid)[0]["id"]
        for n, name in [(1, "Um"), (2, "Dois"), (3, "Três")]:
            self.c.post(f"/admin/temporadas/{s1}/episodios/novo", data={**base, "number": n, "title": name, "published": "1", "intro_start": "0", "intro_end": "0"}, content_type="multipart/form-data")
        self.assertEqual(self.c.post(f"/admin/temporadas/{s1}/episodios/novo", data={**base, "number": 2, "title": "Dup", "intro_start": "0", "intro_end": "0"}, content_type="multipart/form-data").status_code, 422)
        self.assertEqual(self.c.post(f"/admin/temporadas/{s1}/episodios/novo", data={**base, "number": 9, "title": "Intro ruim", "intro_start": "50", "intro_end": "10"}, content_type="multipart/form-data").status_code, 422)
        ep = lambda n: self.sql("SELECT id FROM episodes WHERE season_id=? AND number=?", s1, n)[0]["id"]
        self.c.post(f"/admin/episodios/{ep(3)}/mover/acima", data=base)
        order = [r["title"] for r in self.sql("SELECT title FROM episodes WHERE season_id=? ORDER BY number", s1)]
        self.assertEqual(order, ["Um", "Três", "Dois"])
        self.c.post(f"/admin/episodios/{ep(1)}/editar", data={**base, "number": "1", "title": "Um (editado)", "published": "1", "intro_start": "5", "intro_end": "30"}, content_type="multipart/form-data")
        self.assertEqual(self.sql("SELECT title,intro_end FROM episodes WHERE id=?", ep(1))[0]["intro_end"], 30)
        self.c.post(f"/admin/temporadas/{s1}/publicar", data=base)
        self.assertNotIn("Um (editado)", self.app.test_client().get(f"/serie/{sid}").get_data(as_text=True))
        self.c.post(f"/admin/temporadas/{s1}/publicar", data=base)
        self.assertIn("Um (editado)", self.app.test_client().get(f"/serie/{sid}").get_data(as_text=True))
        self.c.post(f"/admin/episodios/{ep(2)}/excluir", data=base)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM episodes WHERE season_id=?", s1)[0]["c"], 2)
        self.c.post(f"/admin/series/{sid}/excluir", data=base)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM episodes WHERE season_id=?", s1)[0]["c"], 0)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM seasons WHERE series_id=?", sid)[0]["c"], 0)

    def test_categories_crud_and_assignment(self):
        base = {"csrf_token": self.t}
        self.c.post("/admin/categorias", data={**base, "name": "Para a família"})
        cid = self.sql("SELECT id FROM categories WHERE slug='para-a-familia'")[0]["id"]
        self.c.post(f"/admin/categorias/{cid}/editar", data={**base, "name": "Para a família", "visible": "1", "items": ["10002", "20001", "999999"]})
        self.assertEqual({r["content_id"] for r in self.sql("SELECT content_id FROM content_categories WHERE category_id=?", cid)}, {10002, 20001})
        self.assertIn("A Origem", self.c.get("/categoria/para-a-familia").get_data(as_text=True))
        self.c.post("/admin/categorias", data={**base, "name": "para a familia"})      # duplicada
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM categories WHERE slug='para-a-familia'")[0]["c"], 1)
        first = self.sql("SELECT id FROM categories ORDER BY position LIMIT 1")[0]["id"]
        self.c.post(f"/admin/categorias/{cid}/mover/acima", data=base)
        self.c.post(f"/admin/categorias/{cid}/excluir", data=base)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM categories WHERE id=?", cid)[0]["c"], 0)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM content_categories WHERE category_id=?", cid)[0]["c"], 0)
        self.assertEqual(self.c.get("/categoria/para-a-familia").status_code, 404)

    def test_home_sections_order_visibility_manual_and_banners(self):
        base = {"csrf_token": self.t}
        before = [r["id"] for r in self.sql("SELECT id FROM home_sections ORDER BY position,id")]
        self.c.post(f"/admin/home/secoes/{before[3]}/mover/acima", data=base)
        after = [r["id"] for r in self.sql("SELECT id FROM home_sections ORDER BY position,id")]
        self.assertEqual(after[2], before[3])
        self.assertEqual(after[3], before[2])
        pop = self.sql("SELECT id FROM home_sections WHERE kind='popular_movies'")[0]["id"]
        self.c.post(f"/admin/home/secoes/{pop}/editar", data={**base, "title": "Top Filmes", "item_limit": "5", "visible": "1"})
        html = self.app.test_client().get("/").get_data(as_text=True)
        self.assertIn("Top Filmes", html)
        self.c.post(f"/admin/home/secoes/{pop}/editar", data={**base, "title": "Top Filmes", "item_limit": "5"})   # sem 'visible'
        self.assertNotIn("Top Filmes", self.app.test_client().get("/").get_data(as_text=True))
        self.c.post("/admin/home/secoes", data={**base, "kind": "manual", "title": "Escolhas da casa"})
        sec = self.sql("SELECT id FROM home_sections WHERE kind='manual'")[0]["id"]
        self.c.post(f"/admin/home/secoes/{sec}/itens", data={**base, "items": ["10005", "10006"]})
        self.assertIn("Escolhas da casa", self.app.test_client().get("/").get_data(as_text=True))
        self.c.post("/admin/home/banners", data={**base, "kind": "promo", "title": "Maratona de Natal", "subtitle": "Toda a semana", "link_url": "/filmes", "active": "1"}, content_type="multipart/form-data")
        self.c.post("/admin/home/banners", data={**base, "kind": "hero", "title": "Banner Principal Teste", "content_id": "10002", "active": "1", "image_file": (io.BytesIO(PNG), "b.png")}, content_type="multipart/form-data")
        self.c.post("/admin/home/banners", data={**base, "kind": "promo", "title": "Link ruim", "link_url": "javascript:alert(1)", "active": "1"}, content_type="multipart/form-data")
        home = self.app.test_client().get("/").get_data(as_text=True)
        self.assertIn("Maratona de Natal", home)
        self.assertIn("Banner Principal Teste", home)
        self.assertNotIn("Link ruim", home)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM banners")[0]["c"], 2)
        self.c.post(f"/admin/home/secoes/{sec}/excluir", data=base)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM home_section_items")[0]["c"], 0)

    def test_users_management(self):
        cu = self.app.test_client()
        self.user("Carla", "carla@x.com", cu)
        tu = self.tok(cu)
        cu.post("/lista/10002", data={"csrf_token": tu})
        cu.post("/curtir/10003", data={"csrf_token": tu})
        uid = self.sql("SELECT id FROM users")[0]["id"]
        self.assertIn("carla@x.com", self.c.get("/admin/usuarios?q=carla").get_data(as_text=True))
        self.assertNotIn("carla@x.com", self.c.get("/admin/usuarios?q=zzz").get_data(as_text=True))
        detail = self.c.get(f"/admin/usuarios/{uid}").get_data(as_text=True)
        self.assertIn("Interestelar", detail)
        self.assertIn("A Origem", detail)
        self.c.post(f"/admin/usuarios/{uid}/bloquear", data={"csrf_token": self.t})
        self.assertEqual(self.sql("SELECT active FROM users")[0]["active"], 0)
        self.assertEqual(cu.get("/minha-lista").status_code, 302)
        self.c.post(f"/admin/usuarios/{uid}/bloquear", data={"csrf_token": self.t})
        self.assertEqual(self.sql("SELECT active FROM users")[0]["active"], 1)
        self.c.post(f"/admin/usuarios/{uid}/excluir", data={"csrf_token": self.t, "confirm_email": "errado@x.com"})
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM users")[0]["c"], 1)
        cu.post("/sala/geral/mensagem", data={"message": "oi"}, headers={"X-CSRF-Token": tu, "X-Requested-With": "x"})
        self.c.post(f"/admin/usuarios/{uid}/excluir", data={"csrf_token": self.t, "confirm_email": "carla@x.com"})
        for table in ("users", "profiles", "my_list", "likes", "chat_messages"):
            self.assertEqual(self.sql(f"SELECT COUNT(*) c FROM {table}")[0]["c"], 0, table)

    def test_settings_maintenance_logo_registration_and_logs(self):
        base = {"csrf_token": self.t}
        self.c.post("/admin/configuracoes", data={**base, "site_name": "Meu Stream", "tagline": "slogan novo", "announcement": "Aviso importante hoje",
                                                  "allow_registration": "1", "maintenance_message": "Voltamos logo", "logo_file": (io.BytesIO(PNG), "logo.png")}, content_type="multipart/form-data")
        anon = self.app.test_client()
        html = anon.get("/").get_data(as_text=True)
        self.assertIn("Meu Stream", html)
        self.assertIn("Aviso importante hoje", html)
        self.assertIn("/static/uploads/", html)
        self.c.post("/admin/configuracoes", data={**base, "site_name": "Meu Stream", "allow_registration": "1", "maintenance": "1", "maintenance_message": "Voltamos logo"}, content_type="multipart/form-data")
        r = anon.get("/")
        self.assertEqual(r.status_code, 503)
        self.assertIn("Voltamos logo", r.get_data(as_text=True))
        self.assertEqual(anon.get("/api/busca?q=a").status_code, 503)
        self.assertEqual(anon.get("/admin/login").status_code, 200)
        self.assertEqual(self.c.get("/").status_code, 200)                    # administrador continua acessando
        self.c.post("/admin/configuracoes", data={**base, "site_name": "Meu Stream"}, content_type="multipart/form-data")   # sem cadastros
        t = self.tok(anon)
        self.assertEqual(anon.post("/cadastro", data={"csrf_token": t, "name": "Ana", "email": "a@x.com", "password": "senha1234", "password2": "senha1234"}).status_code, 422)
        self.assertEqual(self.c.post("/admin/configuracoes", data={**base, "site_name": "x"}, content_type="multipart/form-data").status_code, 302)
        logs = self.c.get("/admin/registros").get_data(as_text=True)
        self.assertIn("alterar configurações", logs)
        self.assertIn("login", logs)

    def test_admin_actions_are_logged(self):
        self.new_movie(self.t, "Filme Logado")
        mid = self.sql("SELECT id FROM movies WHERE title='Filme Logado'")[0]["id"]
        self.c.post(f"/admin/filmes/{mid}/excluir", data={"csrf_token": self.t})
        actions = [r["action"] for r in self.sql("SELECT action FROM admin_logs")]
        for a in ("login", "criar filme", "excluir filme"):
            self.assertIn(a, actions)

    def test_backup_create_list_download(self):
        t = self.t
        self.c.post("/admin/backup", data={"csrf_token": t})
        files = list(Path(self.app.config["BACKUP_DIR"]).glob("remember-*-manual.db"))
        self.assertEqual(len(files), 1)
        conn = sqlite3.connect(files[0])
        self.assertGreater(conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0], 0)
        conn.close()
        self.assertIn(files[0].name, self.c.get("/admin/configuracoes").get_data(as_text=True))
        r = self.c.get(f"/admin/backup/{files[0].name}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/admin/backup/../../app.py").status_code, 404)
        self.assertEqual(self.c.get("/admin/backup/qualquer.db").status_code, 404)


class LocalMail(Base):
    def test_local_email_is_visible_in_a_normal_run(self):
        """Fora do modo de teste, o código de recuperação (SMTP ausente) precisa chegar ao terminal: o logger tem de aceitar INFO."""
        import contextlib
        import logging
        boot = io.StringIO()
        with contextlib.redirect_stderr(boot):
            app = create_app({"DB_PATH": os.path.join(self.tmp, "m.db"), "UPLOAD_DIR": os.path.join(self.tmp, "up"),
                              "MEDIA_DIR": os.path.join(self.tmp, "media"), "BACKUP_DIR": os.path.join(self.tmp, "bk")})
        self.assertFalse(app.config["TESTING"])
        self.assertNotIn("SECRET_KEY não definida", boot.getvalue())            # tudo configurado: nenhum aviso de partida
        self.assertNotIn("Administrador principal não configurado", boot.getvalue())
        self.assertTrue(app.logger.isEnabledFor(logging.INFO))
        c = app.test_client()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            c.get("/entrar")
            with c.session_transaction() as s:
                t = s["csrf_token"]
            c.post("/cadastro", data={"csrf_token": t, "name": "Ana", "email": "ana@x.com", "password": "senha1234", "password2": "senha1234"})
            with c.session_transaction() as s:
                s.clear()
            c.get("/entrar")
            with c.session_transaction() as s:
                t = s["csrf_token"]
            c.post("/recuperar", data={"csrf_token": t, "email": "ana@x.com"})
        self.assertRegex(err.getvalue(), r"E-MAIL LOCAL[\s\S]*código de recuperação é \d{6}")


class StartupHints(Base):
    def test_unconfigured_install_explains_what_to_do(self):
        import contextlib
        from unittest import mock
        env = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD_HASH")}
        err = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("dotenv.load_dotenv"), contextlib.redirect_stderr(err):
            create_app({"DB_PATH": os.path.join(self.tmp, "h.db"), "UPLOAD_DIR": os.path.join(self.tmp, "up"),
                        "MEDIA_DIR": os.path.join(self.tmp, "media"), "BACKUP_DIR": os.path.join(self.tmp, "bk")})
        self.assertIn("SECRET_KEY não definida", err.getvalue())
        self.assertIn("Administrador principal não configurado", err.getvalue())
        self.assertIn("configurar_env.py", err.getvalue())


class Proxy(Base):
    def test_trust_proxy_is_opt_in(self):
        hdr = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.9"}
        self.assertNotIn("Strict-Transport-Security", self.c.get("/", headers=hdr).headers)     # padrão: cabeçalhos ignorados
        app = create_app({"DB_PATH": os.path.join(self.tmp, "p.db"), "UPLOAD_DIR": os.path.join(self.tmp, "up"),
                          "MEDIA_DIR": os.path.join(self.tmp, "media"), "BACKUP_DIR": os.path.join(self.tmp, "bk"),
                          "TESTING": True, "TRUST_PROXY": True})
        self.assertIn("Strict-Transport-Security", app.test_client().get("/", headers=hdr).headers)


class SetupScript(unittest.TestCase):
    """configurar_env.py: cria o .env sem expor a senha e nunca sobrescreve um .env existente."""

    def load(self, tmp):
        import importlib.util
        spec = importlib.util.spec_from_file_location("configurar_env_teste", ROOT / "configurar_env.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.ENV = Path(tmp) / ".env"
        mod.EXAMPLE = ROOT / ".env.example"
        return mod

    def run_script(self, mod, email, senhas):
        from unittest import mock
        with mock.patch("builtins.input", return_value=email), mock.patch.object(mod, "getpass", side_effect=senhas), \
                mock.patch("sys.stdout", new=io.StringIO()):
            return mod.main()

    def test_creates_env_with_hash_and_random_secret(self):
        from dotenv import dotenv_values
        from werkzeug.security import check_password_hash
        tmp = tempfile.mkdtemp()
        try:
            mod = self.load(tmp)
            self.assertEqual(self.run_script(mod, " Admin@Teste.com ", ["SenhaForte123", "SenhaForte123"]), 0)
            texto = mod.ENV.read_text(encoding="utf-8")
            self.assertNotIn("SenhaForte123", texto)                       # a senha em si nunca é gravada
            valores = dotenv_values(mod.ENV)
            self.assertEqual(valores["ADMIN_EMAIL"], "admin@teste.com")
            self.assertRegex(valores["SECRET_KEY"], r"^[0-9a-f]{64}$")
            self.assertTrue(check_password_hash(valores["ADMIN_PASSWORD_HASH"], "SenhaForte123"))
            self.assertEqual(valores["MAX_VIDEO_MB"], "1024")              # o restante vem do .env.example
            self.assertEqual(texto.count("SECRET_KEY="), 1)
            # segunda execução: não sobrescreve
            before = texto
            self.assertEqual(self.run_script(mod, "outro@x.com", ["SenhaForte999", "SenhaForte999"]), 1)
            self.assertEqual(mod.ENV.read_text(encoding="utf-8"), before)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_rejects_bad_email_short_or_mismatched_password(self):
        tmp = tempfile.mkdtemp()
        try:
            mod = self.load(tmp)
            self.assertEqual(self.run_script(mod, "sem-arroba", ["SenhaForte123", "SenhaForte123"]), 1)
            self.assertEqual(self.run_script(mod, "a@b.com", ["curta"]), 1)
            self.assertEqual(self.run_script(mod, "a@b.com", ["SenhaForte123", "SenhaDiferente1"]), 1)
            self.assertFalse(mod.ENV.exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_example_file_has_no_secrets(self):
        from dotenv import dotenv_values
        v = dotenv_values(ROOT / ".env.example")
        for chave in ("SECRET_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD_HASH"):
            self.assertIn(chave, v)
            self.assertFalse(v[chave], f"{chave} no .env.example deve ficar vazio")


class Helpers(unittest.TestCase):
    def test_localtime_filter_marks_utc_and_escapes(self):
        from remember.security import localtime
        html = str(localtime("2026-12-17 20:30:00"))
        self.assertIn('datetime="2026-12-17T20:30:00+00:00"', html)
        self.assertIn('data-local="datetime"', html)
        self.assertIn("2026-12-17 20:30 UTC", html)
        self.assertIn('data-local="date"', str(localtime("2026-12-17", with_time=False)))
        self.assertEqual(str(localtime("")), "")
        evil = str(localtime('"><script>alert(1)</script>'))
        self.assertNotIn("<script>", evil)


if __name__ == "__main__":
    unittest.main()
