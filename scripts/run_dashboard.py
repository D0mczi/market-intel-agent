#!/usr/bin/env python
"""Launch the Streamlit review dashboard."""
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    app_path = PROJECT_ROOT / "src" / "review" / "streamlit_app.py"
    port = os.environ.get("DASHBOARD_PORT", "8501")
    cmd = [
        sys.executable, "-m", "streamlit", "run", str(app_path),
        "--server.port", port,
        "--server.address", "0.0.0.0",
    ]
    print(f"Launching dashboard: {' '.join(cmd)}")
    subprocess.run(cmd)


if __name__ == "__main__":
    main()
