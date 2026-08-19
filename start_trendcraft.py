"""
TrendCraft — One-Command Development Launcher

Starts:
    1. FastAPI backend
    2. Telegram bot + scheduler
    3. Frontend development server

Safety:
    - Uses the project .venv Python
    - Avoids duplicate API/frontend processes by checking ports
    - Avoids duplicate Telegram bot processes by checking
      running Python command lines
    - Automatic trading remains disabled

Usage:

    cd C:\\Users\\HP\\OneDrive\\Desktop\\Project\\forex-bot-main
    python start_trendcraft.py
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(
    __file__
).resolve().parent

PROJECT_DIR = BASE_DIR.parent

VENV_DIR = (
    PROJECT_DIR / ".venv"
)

if os.name == "nt":
    VENV_PYTHON = (
        VENV_DIR
        / "Scripts"
        / "python.exe"
    )
else:
    VENV_PYTHON = (
        VENV_DIR
        / "bin"
        / "python"
    )

FRONTEND_DIR = (
    BASE_DIR / "trendcraft-web"
)


# ============================================================
# NETWORK
# ============================================================

API_HOST = "127.0.0.1"
API_PORT = 8000

WEB_HOST = "127.0.0.1"
WEB_PORT = 5173


# ============================================================
# PROCESS HELPERS
# ============================================================

def port_in_use(
    host: str,
    port: int,
) -> bool:
    """
    Return True if something is already listening
    on the requested host/port.
    """

    sock = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    )

    sock.settimeout(0.5)

    try:

        return (
            sock.connect_ex(
                (host, port)
            )
            == 0
        )

    finally:

        sock.close()


def wait_for_port(
    host: str,
    port: int,
    timeout: float = 15.0,
) -> bool:
    """
    Wait until a service starts listening.
    """

    started = time.time()

    while (
        time.time() - started
        < timeout
    ):

        if port_in_use(
            host,
            port,
        ):

            return True

        time.sleep(0.5)

    return False


def python_processes() -> list[str]:
    """
    Return command lines of currently running
    python.exe processes on Windows.

    On non-Windows systems this returns an empty list.
    """

    if os.name != "nt":
        return []

    try:

        result = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                (
                    "Get-CimInstance "
                    "Win32_Process "
                    "-Filter \"name = 'python.exe'\" "
                    "| Select-Object -ExpandProperty CommandLine"
                ),
            ],
            text=True,
            encoding="utf-8",
            errors="ignore",
        )

        return [
            line.strip()
            for line in result.splitlines()
            if line.strip()
        ]

    except Exception:

        return []


def process_running(
    script_name: str,
) -> bool:
    """
    Detect whether a specific Python script is already running.

    Example:
        process_running("bot.py")
    """

    target = script_name.lower()

    for command_line in python_processes():

        if target in command_line.lower():

            return True

    return False


def start_window(
    title: str,
    command: list[str],
    cwd: Path,
):
    """
    Start a process in a separate Windows console.
    """

    print(
        f"[START] {title}"
    )

    if os.name != "nt":

        return subprocess.Popen(
            command,
            cwd=str(cwd),
        )

    command_text = (
        subprocess.list2cmdline(
            command
        )
    )

    return subprocess.Popen(
        [
            "cmd.exe",
            "/k",
            (
                f"title {title} && "
                f"{command_text}"
            ),
        ],
        cwd=str(cwd),
        creationflags=(
            subprocess.CREATE_NEW_CONSOLE
        ),
    )


# ============================================================
# VALIDATION
# ============================================================

def validate_environment() -> bool:
    """
    Validate the important project paths.
    """

    print(
        f"Python:   {VENV_PYTHON}"
    )

    print(
        f"Backend:  {BASE_DIR}"
    )

    print(
        f"Frontend: {FRONTEND_DIR}"
    )

    print()

    if not VENV_PYTHON.exists():

        print(
            "[ERROR] Project virtual environment "
            "Python was not found:"
        )

        print(
            VENV_PYTHON
        )

        print()

        print(
            "Expected:"
        )

        print(
            PROJECT_DIR
            / ".venv"
            / "Scripts"
            / "python.exe"
        )

        return False

    if not FRONTEND_DIR.exists():

        print(
            "[ERROR] Frontend directory does not exist:"
        )

        print(
            FRONTEND_DIR
        )

        return False

    required_files = [
        "index.html",
        "style.css",
        "app.js",
    ]

    missing_files = []

    for filename in required_files:

        path = (
            FRONTEND_DIR
            / filename
        )

        if not path.exists():

            missing_files.append(
                filename
            )

    if missing_files:

        print(
            "[ERROR] Frontend files missing:"
        )

        for filename in missing_files:

            print(
                f"  - {filename}"
            )

        return False

    return True


# ============================================================
# API
# ============================================================

def start_api() -> None:
    """
    Start FastAPI only if port 8000 is free.
    """

    if port_in_use(
        API_HOST,
        API_PORT,
    ):

        print(
            f"[SKIP] API already running on "
            f"{API_HOST}:{API_PORT}"
        )

        return

    start_window(
        "TrendCraft API",
        [
            str(VENV_PYTHON),
            "-m",
            "uvicorn",
            "trendcraft_api:app",
            "--host",
            API_HOST,
            "--port",
            str(API_PORT),
        ],
        BASE_DIR,
    )

    if wait_for_port(
        API_HOST,
        API_PORT,
    ):

        print(
            "[OK] API is listening."
        )

    else:

        print(
            "[ERROR] API did not start "
            "within 15 seconds."
        )


# ============================================================
# TELEGRAM BOT
# ============================================================

def start_telegram() -> None:
    """
    Start bot.py only if another bot.py is not already running.

    This is the important duplicate-protection logic.
    """

    if process_running(
        "bot.py"
    ):

        print(
            "[SKIP] Telegram bot already running."
        )

        return

    start_window(
        "TrendCraft Telegram + Scheduler",
        [
            str(VENV_PYTHON),
            "bot.py",
        ],
        BASE_DIR,
    )

    print(
        "[OK] Telegram + Scheduler started."
    )


# ============================================================
# FRONTEND
# ============================================================

def start_frontend() -> None:
    """
    Start the static frontend only if port 5173 is free.
    """

    if port_in_use(
        WEB_HOST,
        WEB_PORT,
    ):

        print(
            f"[SKIP] Frontend already running on "
            f"{WEB_HOST}:{WEB_PORT}"
        )

        return

    start_window(
        "TrendCraft Frontend",
        [
            str(VENV_PYTHON),
            "-m",
            "http.server",
            str(WEB_PORT),
            "--bind",
            WEB_HOST,
        ],
        FRONTEND_DIR,
    )

    if wait_for_port(
        WEB_HOST,
        WEB_PORT,
    ):

        print(
            "[OK] Frontend is listening."
        )

    else:

        print(
            "[ERROR] Frontend did not start "
            "within 15 seconds."
        )


# ============================================================
# STATUS
# ============================================================

def print_status() -> None:

    print()
    print("=" * 70)
    print("TRENDCRAFT SERVICES")
    print("=" * 70)

    print(
        f"Python:    {VENV_PYTHON}"
    )

    print(
        f"Web:       http://{WEB_HOST}:{WEB_PORT}"
    )

    print(
        f"API:       http://{API_HOST}:{API_PORT}"
    )

    print(
        f"API Docs:  http://{API_HOST}:{API_PORT}/docs"
    )

    if port_in_use(
        API_HOST,
        API_PORT,
    ):

        print(
            "API:       RUNNING"
        )

    else:

        print(
            "API:       NOT RUNNING"
        )

    if port_in_use(
        WEB_HOST,
        WEB_PORT,
    ):

        print(
            "Frontend:  RUNNING"
        )

    else:

        print(
            "Frontend:  NOT RUNNING"
        )

    if process_running(
        "bot.py"
    ):

        print(
            "Telegram:  RUNNING"
        )

    else:

        print(
            "Telegram:  NOT RUNNING"
        )

    print(
        "Trading:   MANUAL"
    )

    print(
        "Auto execution: DISABLED"
    )

    print("=" * 70)
    print()


# ============================================================
# MAIN
# ============================================================

def main() -> int:

    print()
    print("=" * 70)
    print("TRENDCRAFT DEVELOPMENT LAUNCHER")
    print("=" * 70)
    print()

    if not validate_environment():

        print()
        print(
            "[ERROR] Environment validation failed."
        )

        return 1

    print()

    # --------------------------------------------------------
    # Start services
    # --------------------------------------------------------

    start_api()

    start_telegram()

    start_frontend()

    # --------------------------------------------------------
    # Give services time to initialize.
    # --------------------------------------------------------

    time.sleep(2)

    print_status()

    print(
        "Use this command only ONCE for the current session."
    )

    print(
        "The launcher will avoid duplicate API, frontend, "
        "and Telegram processes."
    )

    print()

    return 0


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    raise SystemExit(
        main()
    )