"""Run this file in PyCharm or with Python to start the local app."""
import hashlib
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import venv
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
REQ = ROOT / "requirements.txt"


def interpreter():
    if not (3, 11) <= sys.version_info[:2] < (3, 15):
        raise SystemExit("Use Python 3.11 to 3.14. Python 3.12 is recommended.")
    if all(importlib.util.find_spec(name) is not None for name in
           ("streamlit", "langgraph", "openai", "dotenv", "pypdf", "filelock", "pydantic", "yaml")):
        # A prepared interpreter (e.g. PyCharm) needs no extra install.
        from importlib.metadata import version
        pinned = [line.split("==") for line in REQ.read_text().splitlines() if "==" in line]
        if all(version(name) == required for name, required in pinned):
            return sys.executable
    folder = ROOT / ".venv-study"
    exe = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    stamp = folder / "study-installed.txt"
    fingerprint = hashlib.sha256(REQ.read_bytes()).hexdigest()
    if not exe.exists():
        print("Creating a private environment for StudyMate...", flush=True)
        venv.EnvBuilder(with_pip=True).create(folder)
    if not stamp.exists() or stamp.read_text() != fingerprint:
        print("Installing requirements. Keep this window open. First run needs internet.", flush=True)
        subprocess.run([str(exe), "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(REQ)], check=True)
        stamp.write_text(fingerprint)
    return str(exe)


def open_browser(port):
    for _ in range(120):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                pass
        except OSError:
            time.sleep(0.25)
        else:
            webbrowser.open(f"http://127.0.0.1:{port}")
            return


def launch():
    os.chdir(ROOT)
    exe = interpreter()
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 8501))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    print(f"Open http://127.0.0.1:{port} in your browser. Press Ctrl+C here to stop.", flush=True)
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    return subprocess.call([exe, "-m", "streamlit", "run", "app.py",
                            "--server.address=127.0.0.1", f"--server.port={port}",
                            "--server.headless=true", "--browser.gatherUsageStats=false"])


if __name__ == "__main__":
    try:
        sys.exit(launch())
    except KeyboardInterrupt:
        pass
    except (subprocess.CalledProcessError, OSError) as error:
        print(f"Setup stopped: {error}")
        sys.exit("Check internet access and Python installation. See README.md for manual setup.")
