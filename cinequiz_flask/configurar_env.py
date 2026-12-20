"""Cria o arquivo .env em um passo (no seu computador, no VS Code ou no GitHub Codespaces).

    python configurar_env.py

Pergunta o e-mail e a senha do administrador, gera uma SECRET_KEY aleatória e grava o .env a partir do
.env.example. A senha digitada NÃO é salva em lugar nenhum: só o hash dela (igual ao que gerar_hash.py faz).
Se o .env já existir, nada é alterado.
"""
from __future__ import annotations

import os
import re
import secrets
from getpass import getpass
from pathlib import Path

from werkzeug.security import generate_password_hash

BASE = Path(__file__).resolve().parent
ENV, EXAMPLE = BASE / ".env", BASE / ".env.example"
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def montar_env(valores: dict[str, str], modelo: str) -> str:
    """Copia o modelo trocando o valor das chaves informadas (as que faltarem vão no fim do arquivo)."""
    linhas, usadas = [], set()
    for linha in modelo.splitlines():
        chave = linha.split("=", 1)[0].strip() if "=" in linha and not linha.lstrip().startswith("#") else None
        if chave in valores:
            linha = f"{chave}={valores[chave]}"
            usadas.add(chave)
        linhas.append(linha)
    linhas += [f"{k}={v}" for k, v in valores.items() if k not in usadas]
    return "\n".join(linhas) + "\n"


def main() -> int:
    if ENV.exists():
        print("O arquivo .env já existe: nada foi alterado.")
        print("Para trocar só a senha do administrador rode  python gerar_hash.py  e cole a linha no .env.")
        return 1
    email = input("E-mail do administrador (ex.: voce@gmail.com): ").strip().lower()
    if not EMAIL_RE.fullmatch(email):
        print("E-mail inválido.")
        return 1
    senha = getpass("Senha do administrador (mín. 8 caracteres): ")
    if len(senha) < 8:
        print("Use pelo menos 8 caracteres.")
        return 1
    if senha != getpass("Repita a senha: "):
        print("As senhas não conferem.")
        return 1
    valores = {
        "SECRET_KEY": secrets.token_hex(32),
        "ADMIN_EMAIL": email,
        "ADMIN_PASSWORD_HASH": "'" + generate_password_hash(senha) + "'",
    }
    if os.environ.get("CODESPACES") == "true":      # no Codespaces o servidor precisa escutar fora do localhost
        valores["HOST"] = "0.0.0.0"
    modelo = EXAMPLE.read_text(encoding="utf-8") if EXAMPLE.exists() else ""
    ENV.write_text(montar_env(valores, modelo), encoding="utf-8")
    try:
        ENV.chmod(0o600)
    except OSError:       # Windows não usa permissões Unix
        pass
    print("\nPronto! O arquivo .env foi criado (ele guarda segredos: não o compartilhe).")
    print("Agora rode:  python app.py   e abra  http://127.0.0.1:5000   (painel: /admin/login)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
