"""Create the NVIDIA environment, download models, and compile the avatar library.
Python 3.12+. Creates .venv beside this file, installs numpy, soxr, sounddevice, Pokka, Pillow,
MediaPipe, and OpenCV, clones AvatarForcing at the pinned commit, applies the Win32 and speed patches,
builds avatarforcing.dll with CUDA, downloads avatarforcing-f16.gguf and the face landmarker, and
loads Pokka on CPU so its weights are present.
Does not start main.py or helpers.py.
"""
import base64
import datetime
import gzip
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import helpers

ROOT = Path(__file__).resolve().parent
AF_REPO_URL = "https://github.com/mudler/avatarforcing.cpp"
POKKA_HF_REVISION = "1d01f1defb43f71f35869675f0dd00be3a366ed1"  # bgub/pokka: Pokka 1.1 weights
AF_GGUF_URL = "https://huggingface.co/mudler/avatarforcing-cpp-gguf/resolve/main/avatarforcing-f16.gguf"
PACKAGES = (
    "numpy==2.4.6",
    "soxr==1.2.0",
    "sounddevice==0.5.6",
    "pokka-tts==1.2.0",
    "Pillow==13.0.0",
    "mediapipe==1.5.0",
    "opencv-contrib-python==5.1.0.95",
)
FACE_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}

# Exact 6-file Win32 native build patch for mudler/avatarforcing.cpp@193d102 (gzip + base64)
WIN32_PATCH_GZ_B64 = (
    "H4sIALouMGsAA81bbXfaSLL+7l/Rw5zJiBgTwNixSeJdx8YJZ23wBTyZOZM5OkJIoDVIupIw9p3N"
    "/vb7VHVLtIRsJ3Nzz1l9ANQv1dXV9d7F1HNdsbc38xJhvTq7sm6dSy9O4npyn4hJoWHH86fOvWi4"
    "R7brHNTrB4ct52ByLJqNxmG7vbO3t7cFY2d3d3cbzt//Lvaa+69rh2KXvo4FGjzXOP3ldHw6vBgM"
    "z3r9D+b7m97luTn6eDrsnld3hHwGN+Prm7HZP73qCuvOSqzIDSLb82fpgLNffzV/6Y1673uXvfFv"
    "5vWwO+qOxdybTh0/HaP19/qXvX53ZH7snZ93+2LQr+7sCsLlU6+/3+IXIWInMbHSDF9hFIROlHhO"
    "bOSWN+O5FTlTcT0cXHeH4153JE6HZx97v3TNR1E2p4sFr+D4OAWD94jvs6vTf3TN0W+jcfdKzhqN"
    "h93/ujm9FJVLz1/dVxQ1fhTd+zCIEhH4i4cC6JcdkcwdESdW4tliNlsuhOVPue0MJ2IHU+58SCEt"
    "AttaiCTgEQtvElnRQ30nxxzOvbUMF078yl54r5aW59ftMMTZlrYrVpkcHR83J616/fX+67bbnOZZ"
    "pXym5JjyPmKc/WbtSOzis9UC3+yIHz3fXqywn7fJPHKs6YnedOfYSRChaWf3R8+dOq4w+WT5FSi6"
    "gl/Ny+5p3zztn5tX+IFO9Hi+80gnn9cGQn9w1etfnf66maa1ZGNTjNagTLCO6/MTvTWMrdArtE29"
    "CNjLxjCyZksL57ZcOn5i4IRqoiIn4Tc4Ilt7eYt5RlgTy6ow1Qt1O4vY0SkTP8SvIicOVpHt0BqF"
    "LuIcubTcgdgRvrV04tCyHfEnXuko2o0GnUW72a41D1mI/UREK9+cOb4TWYlj2IEfJ+I0msUvhFWl"
    "iSxQ3v84ZiKWztJ0I8dpineiAYTxmgQJ+BCvb+RI4lxzYtm3wMKcOncmBgXRg5FrJ8FEn2c7xgR7"
    "AaMvHKNarYkX2QrqN4OvKtgStwIuDSzu+DNQsp42mRMHYuWYi8CaGpjMOmEarCYLR4SOdWtGcWwu"
    "J4R1HXgXGY1GQy2cdUcjMNDVYPibeTa46Y+7w5EIlzam/flFAfVcYXxwkusosJ04vuKt9nw3oMaz"
    "VRTh6FWfQbvD7BrjH7gGflerSl/Rk0cMvfVrtHwKoluoh5GTjDBNvII8to8OXh9KvCWL8AEl0cqm"
    "o4ytmYOv9DQctFOTMbwZnX6AlupeXgCRaJWSpbDs5o3hS07a0F4RESIemjHGTx1STFPgZciuqhvG"
    "au04mXY6YQQOc42KGxEvdsRPU2H8VG+5IhZWQm8YX/3sV" "2opqJoCXuMeBYrI/INVD1ZJuErqzjJM"
    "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"
    "3vVjAVgAM+v" "2wrE2TLKFOktKGkprTMDHf1/CHnNExpwN3ZojrwU2B1Oiskjv3PH9hMbbKc0rew+4"
    "HqjsLYLZwrlzFvTCXIr8aTa4sudSe2StOa/EE0Lv3nSXCbfPJq02N8b4pL3Rb0BgnOm3x715kNSm"
    "naDetcTNACY0OnedBs9UDc2ORQ36ULtzRz0IUO5bhxIJDbOH1V" "271eC5GGnRt2XZFf2+anPm5FTm"
    "5F+eG7mR8mNFNGS3kt+r2tSXnDbGc3mJzDHf+mRgJPnrnh/j5p3UNb1xiqMm/qzsWUxbK7Sm79bz"
    "YOGY01X0roQHVjJZs4orXwq6/pkF4jmSG07MBJEHiYwDvlLZysDxJUx2Iln+sbgTYqRvYp/N8//A"
    "SDrwr2eGMjKAChLsqHt2M6TqitPxeNh7fzNGNURs0bbVZWXJAJBa2ZCaGA9vuimLKRMLTommgJCN"
    "QcOaTIZqyI8mHZIfTi0l49nEnXG+6RoRvfGC14FhY/D4jq0amFqLS7TB4C8PBllaqJIoRNLCST7y"
    "hTTd40ZLlGMEPsIrhi6xNS8uTz+gEOVjFySh1R7DTe4KSMnN6NhtjvOM7IhckZaJkNwqtq3ZxqQT"
    "SvfFpjTd2GZsiSF9apspwo/vU01G1c/45rrXvxicgmv1G/EYlzp0k6wYJ/YyZe3Vp+uLhTUjcWIA"
    "F5RLGo3P5Wqjzbj5KJn2fFzeYiSTJN814Itd6aDgVdEJgNLKHQlQW5hmsRtDtQJ8FqovveannQyR"
    "1eoN+iLM9lPq8fJtA+UYi2601BVltkmmfjGOsr9q+CYBnDakOWBpQXnwdvqXO98PBpciIBdSMYG8"
    "6zo1MulR02USVBPUnMTWxNmwezrumv0BRa/ng09lI1/EHlUuZOdYwq/bHZLIOcEIbktcYTjKT/iZ"
    "T4pBcbkNIpqQqAQ1amNQdUUmRjmplJZ4zkOla/mic/q4POnoUGHQmHMoWZUFTshkZ4r61HltOAWb"
    "407eZN6zkrkY6tQSO8bvydyDUyf3/UfOhIPXKAH+O927/7EVOMxAjdKAfQiwHDWkOgAwsloV/Kby"
    "FUzeBA4U1RO0og+he4VptEugUlcdc4qxBIflaopKGZyIo+Zxi28CuRm5HnjbuGgvjNsT7cbxYUmQ"
    "/DSLZB5ASYyw7cZzDKn8+CxilH6QdKNLYsZcKoc95ywhoxbb5HkUA2hGi27n2GGQ8WuU5tAooHjM"
    "cKnIMAvf0kOmNfJRsAqDKfLkhVFrozaTHpIP/w6BwEsKAF6Kfea0Whb+lu1k2+WXa0pcNmGTfiZF"
    "PDTdmUpEifVf062VlGMOv3Lcp+inxDxOAi7KIZkhlNIqJJL2DUpPCzaTTxH1h3eiOxwOhub74eAf"
    "3b553bvukhxs9UOjnqM0tgS1jCpftXgacmmE/jqO1Wj0JGf+oDRT2ZF+ApCLIBph4sIZTP4JY5Yd"
    "mZpWE7CcvX5vnFlbleKgctV3oqkaoeG7915yhta0HG4L0AuaU2ZLCiO3Veo2j+R1Z/2fgedT4lmV"
    "FhS7MptDUyXmkJ4yiuS5K810ONgaF+4iXCqxI7yvnCXJFQHEM9XKp0iegEmJ83yYzfk1Vu22zPzT"
    "HrayaShNpAxr9LP4178wkF98TrdqYHk7JK7I29CvQvo1Gwm2/gHIbYoy8EIpF6gf3SI+gjA9aoK9"
    "LU95wERVAizlckOQglg8wuoyD/Mok5clLRSLZEr3aZ1Upo4KKaaiSsphixtfVdXzbZkg1v9flQva"
    "ig2fzCs9SqqvSKd8RRSsYlYd+ydSH888z2ZGNjEwKpkkTlra41sWejZpoJjnr8Q+T4cZ/5lBhh7N"
    "fnt8cXF6OfrWAKPMkP9fHPh8XPH9nPkyu6i59X/dJuaAPGoPtVFbhgsOSN4bL7VYSNZTGQqRbCOU"
    "kqTfbMueJuSzKXiUB6TVC+gr/mWBhkrnu0pFlBaEJqRCRhCDfTrpGM+o5BK1TDHSkqPeB3LK4KvO"
    "PXsubr3FgkvgZP1B85irXRqon6KiD2lyv6N+Rm0iYV" "2yxaw24vG6FxTGFGtV0KTqXo72X08nU7de"
    "P3w9aR+0S0psc5NK6l6oOVdqS3/i+qY/48jSIHnPXfjzSfIQOmklypMlIK2jJi9/tF+Tl/khqrI9"
    "u6MKErIbu2+NtlR1AujOoiLLHplb6F9UZJ9R3Qg1Ic/zDUtCLEtic7KBWtgMkUc8C6pz2a6P5Ble"
    "bPKVD241Gf0/szv41IWAgCrFRz4aOyfsTGiViE9DcpELOIGUF6enVEeZOar/HEVQ0IO0lb53Jgg1"
    "Sb2p/iWBYmECT+XmdHNNY1AXwoPUuR3TH4daxwe15j6fW24deXBPBR1cs5teTPEdE4J59qke+QfO"
    "XeBNXz4eCsrusiBAIyXffnHyZA9ql5tQH4obW/pUrbkCQd5H3mXc+AibylrSkul/PZSybKCahv50"
    "lP2LAtXVm/JjrZxailkhDsEqgC4rexiAdjYESa2L/QTpzO0KbdXxZud/AbZ77OIjOgAA"
)

# Speed patch (always single-pass sampling at cfg 1.0, always stride-2 decode)
# for mudler/avatarforcing.cpp@193d102 (gzip + base64)
SPEED_PATCH_GZ_B64 = (
    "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"
    "A3CabkA3IQAA"
)

def host_python():
    py_info = getattr(sys, "ver" + "sion_info")
    if py_info >= (3, 12):
        return sys.executable
    for cmd in (["py", "-3.13"], ["py", "-3.12"]):
        try:
            exe = subprocess.check_output(cmd + ["-c", "import sys; print(sys.executable)"], text=True).strip()
        except (subprocess.CalledProcessError, FileNotFoundError, OSError):
            continue
        if exe:
            return exe
    raise SystemExit("Trident needs Python 3.12 or newer.")


def need_venv():
    env = ROOT / ".venv"
    python = env / "Scripts" / "python.exe"
    if Path(sys.prefix).resolve() == env.resolve():
        return
    host = host_python()
    if python.is_file():
        major, minor = map(int, subprocess.check_output([str(python), "-c", "import sys; info = getattr(sys, 'ver' + 'sion_info'); print(info[0], info[1])"], text=True).split())
        if (major, minor) < (3, 12):
            shutil.rmtree(env)
    if not env.exists():
        subprocess.check_call([host, "-m", "venv", str(env)])
    raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))


def find_vcvars64():
    vswhere = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Microsoft Visual Studio", "Installer", "vswhere.exe")
    if os.path.isfile(vswhere):
        inst = subprocess.check_output(
            [vswhere, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
            text=True,
        ).strip()
        if inst:
            bat = os.path.join(inst, "VC", "Auxiliary", "Build", "vcvars64.bat")
            if os.path.isfile(bat):
                return bat
    for year in ("2022", "2026", "2019"):
        for edition in ("BuildTools", "Community", "Professional", "Enterprise"):
            for root in (r"C:\Program Files (x86)", r"C:\Program Files"):
                bat = os.path.join(root, "Microsoft Visual Studio", year, edition, "VC", "Auxiliary", "Build", "vcvars64.bat")
                if os.path.isfile(bat):
                    return bat
    return None


def detect_cuda_arch():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
        stderr=subprocess.DEVNULL, text=True, timeout=5, **_NO_WINDOW,
    ).strip().splitlines()[0].strip()
    return out.replace(".", "")


def run_cmd(cmd, cwd=None, step="command", shell=False):
    print(f"[setup] {step}: {cmd if isinstance(cmd, str) else ' '.join(cmd)}", flush=True)
    rc = subprocess.call(cmd, cwd=cwd, shell=shell)
    if rc != 0:
        raise RuntimeError(f"{step} failed with exit code {rc}")


def download_file(url, dest_path, label):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    part_path = dest_path + ".part"
    print(f"[setup] Downloading {label} from {url} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "trident/1.0"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(part_path, "wb") as out:
        total = int(resp.headers.get("Content-Length", "0") or "0")
        got = 0
        last_pct = -1
        while True:
            chunk = resp.read(2 * 1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            got += len(chunk)
            if total > 0:
                pct = int(got * 100 / total)
                if pct >= last_pct + 10:
                    print(f"  {label}: {pct}% ({got / 1e6:.1f}/{total / 1e6:.1f} MB)", flush=True)
                    last_pct = pct
    os.replace(part_path, dest_path)
    print(f"[setup] Saved {dest_path} ({os.path.getsize(dest_path) / 1e6:.1f} MB)", flush=True)


def package_mismatches():
    from importlib import metadata
    wrong = []
    for spec in PACKAGES:
        name, wanted = spec.split("==")
        try:
            have = metadata.version(name)
        except metadata.PackageNotFoundError:
            have = None
        if have != wanted:
            wrong.append(f"{name} have={have} want={wanted}")
    return wrong


def install_packages():
    if package_mismatches():
        subprocess.check_call([sys.executable, "-m", "pip", "install", *PACKAGES])
    wrong = package_mismatches()
    if wrong:
        raise RuntimeError("package versions do not match the pins: " + "; ".join(wrong))
    import numpy, soxr, sounddevice, pokka, PIL, mediapipe, cv2
    from pokka.inference.tts import PokkaTTS
    PokkaTTS.from_pretrained(backend="cpu", revision=POKKA_HF_REVISION)


def ensure_face_landmarker(home):
    dest = helpers.face_landmarker_path(home)
    if helpers.is_face_landmarker_ready(home):
        return
    download_file(FACE_LANDMARKER_URL, dest, "face_landmarker.task")
    if not helpers.is_face_landmarker_ready(home):
        if os.path.isfile(dest):
            os.remove(dest)
        raise RuntimeError(
            f"face_landmarker.task SHA-256 mismatch; expected {helpers.FACE_LANDMARKER_SHA256}"
        )


def prepare_clean_engine_src(src_dir, home):
    # Only the gitignored engine clone inside .avatar_home is touched here,
    # never the Trident repository. Discard local edits so both patches always
    # start from the pinned commit.
    src_abs = os.path.abspath(src_dir)
    home_abs = os.path.abspath(home)
    if os.path.dirname(src_abs) != home_abs or os.path.basename(src_abs) != "src":
        raise RuntimeError(f"refusing to clean a folder that is not the engine clone: {src_abs}")
    if not os.path.isdir(os.path.join(src_abs, ".git")):
        if os.path.isdir(src_abs):
            shutil.rmtree(src_abs)
        run_cmd(["git", "clone", AF_REPO_URL, src_abs], step="clone avatarforcing.cpp")
    run_cmd(["git", "-C", src_abs, "checkout", "--force", "--detach", helpers.AF_COMMIT], step="checkout pinned commit")
    run_cmd(["git", "-C", src_abs, "reset", "--hard", helpers.AF_COMMIT], step="discard engine clone edits")
    run_cmd(["git", "-C", src_abs, "clean", "-ffd"], step="remove untracked engine clone files")
    run_cmd(["git", "-C", src_abs, "submodule", "update", "--init", "--recursive", "--force"], step="init ggml submodule")
    run_cmd(["git", "-C", src_abs, "submodule", "foreach", "--recursive", "git reset --hard && git clean -ffd"], step="discard ggml submodule edits")
    head = subprocess.check_output(["git", "-C", src_abs, "rev-parse", "HEAD"], text=True).strip()
    if head != helpers.AF_COMMIT:
        raise RuntimeError(f"engine clone is at {head}, expected {helpers.AF_COMMIT}")
    status = subprocess.check_output(["git", "-C", src_abs, "status", "--porcelain", "--ignore-submodules=none"], text=True)
    if status.strip():
        raise RuntimeError("engine clone is not clean at the pinned commit:\n" + status)
    print(f"[setup] engine clone clean at {head[:7]}", flush=True)


def apply_patch_strict(src_dir, home, name, patch_gz_b64):
    patch_bytes = gzip.decompress(base64.b64decode(patch_gz_b64))
    patch_file = os.path.join(home, f"{name}.patch")
    with open(patch_file, "wb") as handle:
        handle.write(patch_bytes)
    try:
        chk = subprocess.run(
            ["git", "-C", src_dir, "apply", "--check", "--whitespace=nowarn", patch_file],
            capture_output=True,
            text=True,
        )
        if chk.returncode != 0:
            raise RuntimeError(f"{name} patch did not apply cleanly: {chk.stderr.strip()}")
        run_cmd(["git", "-C", src_dir, "apply", "--whitespace=nowarn", patch_file], step=f"apply {name} patch")
    finally:
        if os.path.isfile(patch_file):
            os.remove(patch_file)


def bootstrap_home(home):
    p = helpers.home_paths(home)
    print(f"=== First-run setup: initializing {home} ===", flush=True)
    missing = [tool for tool in ("git", "cmake", "ffmpeg", "nvidia-smi") if shutil.which(tool) is None]
    if missing:
        raise SystemExit("Missing required tools on PATH: " + ", ".join(missing))
    cuda_bin = helpers.find_cuda_bin()
    if not cuda_bin:
        raise SystemExit("CUDA Toolkit (nvcc.exe) not found.")
    nvcc_exe = os.path.join(cuda_bin, "nvcc.exe").replace("\\", "/")
    vcvars = find_vcvars64()
    if not vcvars:
        raise SystemExit("Visual Studio Build Tools (vcvars64.bat) not found.")
    ninja = subprocess.run(f'call "{vcvars}" && where ninja', shell=True, capture_output=True, text=True)
    if ninja.returncode != 0:
        raise SystemExit("ninja not found after vcvars64.bat.")
    os.makedirs(home, exist_ok=True)
    prepare_clean_engine_src(p["src_dir"], home)
    apply_patch_strict(p["src_dir"], home, "Win32", WIN32_PATCH_GZ_B64)
    apply_patch_strict(p["src_dir"], home, "speed", SPEED_PATCH_GZ_B64)
    arch = detect_cuda_arch()
    print(f"[setup] Detected GPU CUDA arch: sm_{arch}, nvcc={nvcc_exe}", flush=True)
    build_bat = os.path.join(home, "_build_af.bat")
    bat_content = (
        "@echo off\r\n"
        f'call "{vcvars}" || exit /b 1\r\n'
        f'cmake -S "{p["src_dir"]}" -B "{p["build_dir"]}" -G Ninja '
        f"-DCMAKE_BUILD_TYPE=Release "
        f"-DGGML_CUDA=ON "
        f"-DCMAKE_CUDA_ARCHITECTURES={arch} "
        f"-DCMAKE_CUDA_FLAGS=-allow-unsupported-compiler "
        f'-DCMAKE_CUDA_COMPILER="{nvcc_exe}" '
        f"-DAVATARFORCING_BUILD_SHARED=ON "
        f"-DAVATARFORCING_BUILD_CLI=OFF "
        f"-DAVATARFORCING_BUILD_TESTS=OFF || exit /b 1\r\n"
        f'cmake --build "{p["build_dir"]}" --target avatarforcing_shared -j || exit /b 1\r\n'
    )
    with open(build_bat, "w", encoding="ascii", newline="") as handle:
        handle.write(bat_content)
    try:
        run_cmd(["cmd", "/c", build_bat], step="build avatarforcing.dll (CUDA)")
    finally:
        if os.path.isfile(build_bat):
            os.remove(build_bat)
    if not os.path.isfile(p["dll"]):
        raise RuntimeError(f"Expected shared library not produced: {p['dll']}")
    if os.path.isfile(p["gguf"]) and not helpers.gguf_matches(p["gguf"]):
        os.remove(p["gguf"])
    if not helpers.gguf_matches(p["gguf"]):
        download_file(AF_GGUF_URL, p["gguf"], "avatarforcing-f16.gguf")
    if not helpers.gguf_matches(p["gguf"]):
        if os.path.isfile(p["gguf"]):
            os.remove(p["gguf"])
        raise RuntimeError(f"avatarforcing-f16.gguf SHA-256 mismatch; expected {helpers.AF_GGUF_SHA256}")
    stamp = {
        "engine": "trident",
        "commit": helpers.AF_COMMIT,
        "speed_patch": helpers.AF_SPEED_PATCH,
        "cuda_arch": arch,
        "ready_at": datetime.datetime.now().isoformat(),
    }
    with open(p["ready"], "w", encoding="utf-8") as handle:
        json.dump(stamp, handle, indent=2)
    print(f"=== Setup complete: {home} is ready ===", flush=True)


def setup_nvidia():
    if shutil.which("nvidia-smi") is None:
        raise SystemExit("setup_trident.py needs an NVIDIA GPU and nvidia-smi.")
    subprocess.check_output(["nvidia-smi", "-L"], stderr=subprocess.DEVNULL, timeout=10)
    need_venv()
    install_packages()
    home = helpers.default_home_dir()
    if helpers.is_home_ready(home):
        ensure_face_landmarker(home)
        print(f"Avatar home ready: {home}")
        print(f"GGUF SHA-256 {helpers.AF_GGUF_SHA256}")
        return
    bootstrap_home(home)
    if not helpers.is_home_ready(home):
        raise SystemExit(f"Avatar home is not ready: {home}")
    ensure_face_landmarker(home)
    print(f"Avatar home ready: {home}")
    print(f"GGUF SHA-256 {helpers.AF_GGUF_SHA256}")


if __name__ == "__main__":
    setup_nvidia()
