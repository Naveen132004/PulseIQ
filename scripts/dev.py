"""Developer commands. Needs only Python and Docker.

  python scripts/dev.py up       create .env if missing, build and start everything
  python scripts/dev.py test     run backend tests inside the running stack
  python scripts/dev.py lint     ruff, mypy and architecture rules
  python scripts/dev.py logs     follow logs
  python scripts/dev.py down     stop (data is kept)
"""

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
    target = ROOT / ".env"
    if target.exists():
        return
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    filled = [line + secrets.token_hex(24) if line.endswith("=") else line for line in lines]
    target.write_text("\n".join(filled) + "\n", encoding="utf-8")
    print("Created .env with new random passwords.")


def compose(*args: str) -> int:
    return subprocess.call(["docker", "compose", *args], cwd=ROOT)


def up() -> int:
    code = compose("up", "--build", "--detach", "--wait", "api", "worker", "beat")
    if code == 0:
        print("API ready: http://localhost:8000/docs")
    return code


COMMANDS = {
    "up": up,
    "test": lambda: compose(
        "exec", "-T", "api", "pytest", "-p", "no:cacheprovider", *sys.argv[2:]
    ),
    "lint": lambda: compose("exec", "-T", "api", "sh", "-c", LINT),
    "logs": lambda: compose("logs", "--follow"),
    "down": lambda: compose("down"),
}

if __name__ == "__main__":
    command = COMMANDS.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if command is None:
        raise SystemExit(__doc__)
    ensure_env()
    raise SystemExit(command())
