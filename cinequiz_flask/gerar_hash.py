"""Gera o hash da senha do administrador para colocar no .env (a senha não é salva em lugar nenhum)."""
from getpass import getpass
from werkzeug.security import generate_password_hash

senha = getpass("Senha do administrador (mín. 8 caracteres): ")
if len(senha) < 8:
    raise SystemExit("Use pelo menos 8 caracteres.")
if senha != getpass("Repita a senha: "):
    raise SystemExit("As senhas não conferem.")
print("\nCole esta linha no arquivo .env:\n")
print("ADMIN_PASSWORD_HASH='" + generate_password_hash(senha) + "'")
