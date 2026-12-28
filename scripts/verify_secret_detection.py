#!/usr/bin/env python3
"""Verifica que Gitleaks bloquee secretos y permita marcadores.

Sin argumentos intenta commits reales con el hook de pre-commit.
Con --gitleaks usa ese binario, que es el modo empleado en CI.

Los secretos se generan al azar en un repositorio temporal: nunca se guardan
en este repositorio ni dan acceso a ningun servicio.
"""

import argparse
import base64
import json
import re
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE_ID = re.compile(r"RuleID:\s+(\S+)")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def random_text(alphabet: str, length: int) -> str:
    return "".join(secrets.choice(alphabet) for _ in range(length))


def build_cases() -> list[tuple[str, str, str, str, str | None]]:
    """Devuelve nombre, archivo, contenido, secreto y regla esperada."""
    aws_id = "AKIA" + random_text(string.ascii_uppercase + "234567", 16)
    aws_key = random_text(string.ascii_letters + string.digits, 40)
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64url(json.dumps({"sub": "1", "name": "prueba"}).encode())
    jwt = f"{header}.{payload}.{b64url(secrets.token_bytes(32))}"
    strong = secrets.token_hex(16)
    weak = "Clave" + random_text(string.digits, 4)
    url = "postgresql+psycopg://app:{}@db:5432/fleetsec"

    return [
        ("AWS access key", "a.env", f"AWS_ACCESS_KEY_ID={aws_id}", aws_id, "aws-access-token"),
        ("AWS secret key", "a.env", f"AWS_SECRET_ACCESS_KEY={aws_key}", aws_key, "generic-api-key"),
        ("Token JWT", "a.py", f'token = "{jwt}"', jwt, "jwt"),
        ("URL de BD", "a.env", "DATABASE_URL=" + url.format(strong), strong, "database-url-password"),
        ("URL de BD, clave debil", "a.py", f'url = "{url.format(weak)}"', weak, "database-url-password"),
        ("Password BD en .env", "a.env", f"POSTGRES_PASSWORD={weak}", weak, "database-password-config"),
        ("Password BD en YAML", "a.yml", f"  POSTGRES_PASSWORD: {weak}", weak, "database-password-config"),
        ("Password BD en Python", "a.py", f'db_password = "{weak}"', weak, "database-password-quoted"),
        ("Marcador en URL", "a.env", "DATABASE_URL=" + url.format("change-me"), "", None),
        ("Marcador en .env", "a.env", "POSTGRES_PASSWORD=change-me", "", None),
        ("Variable en Compose", "a.yml", "  POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}", "", None),
        ("Variable en Python", "a.py", 'db_password = os.environ["POSTGRES_PASSWORD"]', "", None),
    ]


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False
    )


def must(cmd: list[str], cwd: Path) -> None:
    result = run(cmd, cwd)
    if result.returncode != 0:
        sys.exit(f"Error al preparar la prueba: {' '.join(cmd)}\n{result.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gitleaks", help="ruta del binario; omite pre-commit")
    args = parser.parse_args()

    if not args.gitleaks and not shutil.which("pre-commit"):
        sys.exit("No se encontro pre-commit. Instalalo o usa --gitleaks RUTA.")

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        must(["git", "init", "-q"], repo)
        must(["git", "config", "user.name", "Prueba"], repo)
        must(["git", "config", "user.email", "prueba@example.com"], repo)
        must(["git", "config", "commit.gpgsign", "false"], repo)
        for name in (".gitleaks.toml", ".pre-commit-config.yaml"):
            shutil.copy(ROOT / name, repo / name)
        must(["git", "add", "."], repo)
        must(["git", "commit", "-q", "--no-verify", "-m", "base"], repo)

        if args.gitleaks:
            binary = str(Path(args.gitleaks).resolve())
            command = [binary, "git", "--pre-commit", "--staged", "--redact", "--verbose", "--no-banner"]
        else:
            must(["pre-commit", "install", "--install-hooks"], repo)
            command = ["git", "commit", "-m", "prueba"]

        for name, filename, content, secret, expected in build_cases():
            path = repo / filename
            path.write_text(content + "\n", encoding="utf-8")
            must(["git", "add", filename], repo)
            result = run(command, repo)
            output = ANSI.sub("", result.stdout)
            rules = set(RULE_ID.findall(output))

            if expected:
                ok = result.returncode != 0 and expected in rules and secret not in output
            else:
                ok = result.returncode == 0 and not rules

            state = "bloqueado" if result.returncode else "permitido"
            detail = ", ".join(sorted(rules)) or "-"
            print(f"[{'OK' if ok else 'FALLA'}] {name:<24} {state:<10} {detail}")
            if not ok:
                failures += 1
                print(output.replace(secret, "REDACTED") if secret else output)

            must(["git", "reset", "-q", "--hard"], repo)
            if path.exists():
                must(["git", "rm", "-q", "-f", filename], repo)
                must(["git", "commit", "-q", "--no-verify", "-m", "limpieza"], repo)

    print(f"\nCasos con falla: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
