"""Developer commands. Needs only Python and Docker.

  python scripts/dev.py up       create .env if missing, build and start everything
  python scripts/dev.py test     run backend tests inside the running stack
  python scripts/dev.py lint     ruff, mypy and architecture rules
  python scripts/dev.py logs     follow logs
  python scripts/dev.py mail     show emails kept locally because no mail server is set;
                                 with an address, send a test email to it
  python scripts/dev.py public   start the website for real visitors, beside development;
                                 more words go to Docker, such as: public down
  python scripts/dev.py down     stop (data is kept)
"""

import re
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINT = (
    "ruff check --no-cache . && ruff format --no-cache --check . "
    "&& mypy --cache-dir /tmp/mypy && lint-imports --no-cache"
)


def ensure_env() -> None:
    """Create .env, or add settings that newer versions need. Existing values never change."""
    target = ROOT / ".env"
    current = target.read_text(encoding="utf-8") if target.exists() else ""
    known = {line.split("=")[0] for line in current.splitlines() if "=" in line}
    added = [
        line + secrets.token_hex(24) if line.endswith("=") else line
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.startswith("#") and line.split("=")[0] not in known
    ]
    if added:
        if current and not current.endswith("\n"):
            current += "\n"
        target.write_text(current + "\n".join(added) + "\n", encoding="utf-8")
        print(f"Added {len(added)} settings to .env; secrets are random.")


def compose(*args: str) -> int:
    return subprocess.call(["docker", "compose", *args], cwd=ROOT)


def up() -> int:
    code = compose("up", "--build", "--detach", "--wait", "api", "worker", "beat")
    if code == 0:
        print("API ready: http://localhost:8000/docs")
    return code


def public() -> int:
    stack = ["-f", "docker-compose.yml", "-f", "docker-compose.public.yml"]
    if len(sys.argv) > 2:
        return compose(*stack, *sys.argv[2:])
    if not re.search(r"^SMTP_HOST=\S", (ROOT / ".env").read_text(encoding="utf-8"), re.M):
        print("Nobody could sign up yet: codes need a mail server. Run scripts\\set-email.ps1 first.")
        return 1
    code = compose(*stack, "up", "--build", "--detach", "--wait", "web", "worker", "beat")
    if code == 0:
        print("Website ready on this computer: http://localhost:8080")
        print("To give it a public address, see 'Put it on the internet' in README.md.")
    return code


COMMANDS = {
    "up": up,
    "test": lambda: compose(
        "exec", "-T", "api", "pytest", "-p", "no:cacheprovider", *sys.argv[2:]
    ),
    "demo": lambda: compose("exec", "-T", "api", "python", "-m", "demo.seed", *sys.argv[2:]),
    "lint": lambda: compose("exec", "-T", "api", "sh", "-c", LINT),
    "mail": lambda: compose(
        "exec", "-T", "api", "python", "-m", "app.integrations.mail", *sys.argv[2:]
    ),
    "public": public,
    "logs": lambda: compose("logs", "--follow"),
    "down": lambda: compose("down"),
}

if __name__ == "__main__":
    command = COMMANDS.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if command is None:
        raise SystemExit(__doc__)
    ensure_env()
    raise SystemExit(command())
