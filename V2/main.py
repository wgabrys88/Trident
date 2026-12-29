"""Trident V2 body. NVIDIA only. Python 3.12+. Run python -B setup_trident.py first.
Callers use speak(). Pokka runs on the CPU, the avatar runs on the GPU, and the
talking head is shown in a window with speakers. Portrait and reference.wav stay
in the Jarvis folder above the Trident repository.
"""
import subprocess
import sys
from pathlib import Path

def _need_venv():
    env = Path(__file__).resolve().parent / ".venv"
    python = env / "Scripts" / "python.exe"
    if not python.is_file():
        raise SystemExit("Run python -B setup_trident.py first.")
    if Path(sys.prefix).resolve() != env.resolve():
        raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))

if __name__ == "__main__":
    _need_venv()

from helpers import speak
