#!/usr/bin/env python3
"""
Create an isolated Python virtual environment for running the mock AI services
required when developing only the frontend + backend stack.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = ROOT / ".venv-web"
MIN_PACKAGES = [
    "fastapi>=0.112.0",
    "uvicorn[standard]>=0.30.0",
    "pydantic>=2.7.0",
    "requests>=2.31.0",
]


def run(cmd: list[str], **kwargs) -> None:
    print(f"[setup] {' '.join(cmd)}")
    subprocess.run(cmd, check=True, **kwargs)


def python_in_venv() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def pip_in_venv() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "pip.exe"
    return VENV_DIR / "bin" / "pip"


def ensure_venv() -> None:
    if VENV_DIR.exists():
        print(f"[setup] Virtualenv already exists at {VENV_DIR}")
        return
    run([sys.executable, "-m", "venv", str(VENV_DIR)])
    print(f"[setup] Created virtualenv at {VENV_DIR}")


def install_requirements() -> None:
    run([str(pip_in_venv()), "install", *MIN_PACKAGES])


def main() -> None:
    ensure_venv()
    install_requirements()
    python_path = python_in_venv()
    print()
    print("Frontend/Backend dev environment ready!")
    print("Next steps:")
    print(f"  1) activate: {'\\'.join(str(VENV_DIR / 'Scripts' / 'activate').split(os.sep)) if os.name == 'nt' else f'source {VENV_DIR}/bin/activate'}")
    print("  2) run mock AI server: python scripts/mock_ai_server.py")
    print("  3) in separate shells run:")
    print("       cd backend && npm install && npm run dev")
    print("       cd frontend && npm install && npm run dev")
    print()
    print("For the full AI stack (RAG + 모델), install: pip install -r requirements.txt")


if __name__ == "__main__":
    main()
