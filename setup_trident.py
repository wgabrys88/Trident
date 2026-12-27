"""Create the laptop voice environment and stop.
Python 3.12+. Creates .venv beside this file, installs Pokka Q8 and the hearing stack, downloads Parakeet and Silero.
Does not start main.py or helpers.py.
NVIDIA setup belongs in setup_nvidia(); this laptop half does not implement it.
"""
import shutil, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def setup_laptop():
    """Create .venv with Python 3.12+, install the voice stack if needed, then stop.
    Packages: Pillow, numpy, sounddevice, soxr, CrispASR Vulkan, pokka-tts==1.0.8.
    Models: Parakeet TDT 0.6B v3 Q8 and Silero VAD. Pokka Q8 weights download on first speak.
    """
    env = ROOT / '.venv'
    python = env / 'Scripts' / 'python.exe'
    if Path(sys.prefix).resolve() != env.resolve():
        if sys.version_info < (3, 12): raise SystemExit('Trident needs Python 3.12 or newer.')
        if python.is_file():
            major, minor = map(int, subprocess.check_output([str(python), '-c', 'import sys; print(sys.version_info[0], sys.version_info[1])'], text=True).split())
            if (major, minor) < (3, 12): shutil.rmtree(env)
        if not env.exists():
            import venv
            venv.create(env, with_pip=True)
        raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))
    models = env / 'models'
    needed = (models / 'parakeet-tdt-0.6b-v3-q8_0.gguf', models / 'ggml-silero-v6.3.0.bin')
    try:
        import pokka, crispasr, numpy, sounddevice, soxr, PIL
        ready = all(path.is_file() for path in needed)
    except ImportError:
        ready = False
    if ready: return
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'Pillow==13.0.0', 'numpy==2.4.6', 'sounddevice==0.5.6', 'soxr==1.2.0', 'pokka-tts==1.0.8',
                           'https://github.com/CrispStrobe/CrispASR/releases/download/v0.8.61/crispasr-0.8.61%2Bvulkan-py3-none-win_amd64.whl'])
    models.mkdir(exist_ok=True)
    for repo, revision, name in (
        ('cstr/parakeet-tdt-0.6b-v3-GGUF', 'dff69b0e675921ffd5a6133f5fbe2aac690d3ec3', 'parakeet-tdt-0.6b-v3-q8_0.gguf'),
        ('ggml-org/whisper-vad', 'c37ea01db919723597240467db0bae632603c373', 'ggml-silero-v6.3.0.bin'),
    ):
        target = models / name
        if not target.is_file():
            urllib.request.urlretrieve(f'https://huggingface.co/{repo}/resolve/{revision}/{name}', target)

def setup_nvidia():
    """NVIDIA half. The NVIDIA agent will add avatar-server setup here. This laptop half does not implement it."""
    raise SystemExit('setup_nvidia() is not implemented on this laptop half.')

if __name__ == '__main__':
    setup_laptop()
