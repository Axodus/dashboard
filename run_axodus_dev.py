"""Launch the local Axodus dashboard using the installed Hummingbot DEV API."""
import os
import sys
from pathlib import Path

from dotenv import dotenv_values


def main():
    root = Path(__file__).resolve().parent
    settings = dotenv_values(root.parent / "hummingbot-api" / ".env", interpolate=False)
    if not settings.get("USERNAME") or not settings.get("PASSWORD"):
        raise SystemExit("Hummingbot DEV credentials unavailable")
    os.chdir(root)
    os.environ.update(
        BACKEND_API_HOST="127.0.0.1",
        BACKEND_API_PORT="8000",
        BACKEND_API_USERNAME=settings["USERNAME"],
        BACKEND_API_PASSWORD=settings["PASSWORD"],
    )
    os.execv(sys.executable, [
        sys.executable, "-B", "-m", "streamlit", "run", "main.py",
        "--server.address", "127.0.0.1", "--server.port", "8502",
        "--server.headless", "true", "--browser.gatherUsageStats", "false",
    ])


if __name__ == "__main__":
    main()
