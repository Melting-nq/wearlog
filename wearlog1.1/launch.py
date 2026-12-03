"""Create a project-local environment on first use and start the local UI."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv


def main():
    if not (3, 9) <= sys.version_info[:2] <= (3, 12):
        sys.exit("请使用 Python 3.9–3.12 启动，推荐 Python 3.12。")
    project = Path(__file__).resolve().parent
    os.chdir(project)
    env = project / ".venv"
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not exe.exists():
        venv.create(env, with_pip=True)
    signature = hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest()
    marker = env / "wearlog-dependencies"
    if not marker.exists() or marker.read_text() != signature:
        subprocess.run([str(exe), "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        marker.write_text(signature)
    return subprocess.call([str(exe), "-m", "streamlit", "run", "app.py",
                            "--server.address=127.0.0.1", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
