from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parent
    sep = ";" if sys.platform.startswith("win") else ":"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--name",
        "PlayMapLocal",
        "--add-data",
        f"assets{sep}assets",
        "--collect-all",
        "mediapipe",
        "--collect-all",
        "pyrealsense2",
        "main.py",
    ]
    subprocess.run(cmd, cwd=root, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
