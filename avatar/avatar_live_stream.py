#!/usr/bin/env python3
r"""
avatar_live_stream.py — NVIDIA talking-head server for Trident.

This computer runs the avatar server. The laptop runs main.py and helpers.py
and sends speech here.

Obtain the living branch:
  git clone --branch runner-h-self-evolve --single-branch https://github.com/wgabrys88/Trident.git Trident

Required tools on PATH: git, cmake, ffmpeg, nvidia-smi, Python 3.
First run also needs CUDA nvcc, Visual Studio vcvars64.bat, and ninja after vcvars.

Setup and run:
  python -B avatar/avatar_live_stream.py --setup-only
  python -B avatar/avatar_live_stream.py

First run builds avatarforcing.dll from mudler/avatarforcing.cpp at
193d102b91ccc5e8b77d8508749acfc234936228 and downloads avatarforcing-f16.gguf.
The ready home is reused only when .ready commit matches and the GGUF SHA-256 is
273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d.
Later runs load that warm model.

Portrait: pass --ref, or place a face-centred 512x512 wojciech_portrait.png in
the Jarvis folder beside this repository. Any other size is rejected.

Laptop contract:
  TCP 1234, bind 0.0.0.0. Headerless 16000 Hz mono signed 16-bit little-endian PCM.
  20 ms / 640-byte frames. Silent connected chunks step idle. Speech chunks go
  through push_phrase. Pink noise is mixed on speech chunks only.
  HTTP 8080 viewer at /, GET /health, POST /caption JSON {"text":"..."}.
  Omitted delay_ms becomes 2200.

Other inputs: --stream-wav, --stdin-pcm. Other outputs: --out, --stdout-rgb.
"""
import argparse
import array
import base64
import collections
import ctypes
import datetime
import glob
import gzip
import http.server
import json
import math
import os
import queue
import random
import select
import shutil
import atexit
import hashlib
import platform
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import wave

# ---------------------------------------------------------------------------
# Pinned reproducible sources (all verified live)
# ---------------------------------------------------------------------------
AF_REPO_URL = "https://github.com/mudler/avatarforcing.cpp"
AF_COMMIT = "193d102b91ccc5e8b77d8508749acfc234936228"
AF_GGUF_URL = "https://huggingface.co/mudler/avatarforcing-cpp-gguf/resolve/main/avatarforcing-f16.gguf"
AF_GGUF_SHA256 = "273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d"
AF_GGUF_BYTES = 703_769_248

AVATARFORCING_ABI_VERSION = 1
AVATARFORCING_LIVE_QUEUE_FULL = -2
AVATARFORCING_LIVE_DROPPED = -3

# Exact 6-file Win32 native build patch for mudler/avatarforcing.cpp@193d102 (gzip + base64)
WIN32_PATCH_GZ_B64 = (
    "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"
)


# ---------------------------------------------------------------------------
# Permanent Structured Logging Subsystem (Human .log + Machine .jsonl)
# ---------------------------------------------------------------------------
_LEVEL_NUM = {"DEBUG": 10, "INFO": 20, "WARN": 30, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}


def default_log_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


def _get_process_rss_mb():
    """Return current process resident memory in MB using pure stdlib/ctypes."""
    try:
        if os.name == "nt":
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]
            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            hproc = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 1)
        else:
            with open("/proc/self/statm", "r", encoding="utf-8") as f:
                rss_pages = int(f.read().split()[1])
            return round((rss_pages * os.sysconf("SC_PAGE_SIZE")) / (1024.0 * 1024.0), 1)
    except Exception:
        pass
    return None


def _file_sha256(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def _list_local_ipv4s():
    ips = set()
    try:
        host = socket.gethostname()
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except Exception:
        pass
    return sorted(ips)


class PermanentLogger:
    """Thread-safe, line-buffered permanent logger writing both human .log and structured .jsonl."""

    def __init__(self):
        self._lock = threading.Lock()
        self._start_mono = time.monotonic()
        self._level = _LEVEL_NUM["INFO"]
        self._log_file = None
        self._jsonl_file = None
        self.log_path = None
        self.jsonl_path = None
        self.log_dir = None
        self.run_id = None
        self._closed = False

    def init(self, log_dir=None, level="INFO"):
        with self._lock:
            if self._log_file is not None:
                return
            self._level = _LEVEL_NUM.get(str(level).upper(), 20)
            self.log_dir = os.path.abspath(log_dir or default_log_dir())
            os.makedirs(self.log_dir, exist_ok=True)
            now = datetime.datetime.now().astimezone()
            self.run_id = f"{now.strftime('%Y%m%d_%H%M%S')}_pid{os.getpid()}"
            self.log_path = os.path.join(self.log_dir, f"avatar_live_{self.run_id}.log")
            self.jsonl_path = os.path.join(self.log_dir, f"avatar_live_{self.run_id}.jsonl")
            self._log_file = open(self.log_path, "a", encoding="utf-8", buffering=1)
            self._jsonl_file = open(self.jsonl_path, "a", encoding="utf-8", buffering=1)
            try:
                latest_ptr = os.path.join(self.log_dir, "LATEST_RUN.txt")
                with open(latest_ptr, "w", encoding="utf-8") as pf:
                    pf.write(f"run_id={self.run_id}\nlog={self.log_path}\njsonl={self.jsonl_path}\n")
            except OSError:
                pass

    def emit(self, msg, level="INFO", tag="APP", event=None, data=None):
        lvl_name = str(level).upper()
        if lvl_name == "WARNING":
            lvl_name = "WARN"
        lvl_num = _LEVEL_NUM.get(lvl_name, 20)
        if lvl_num < self._level:
            return
        now = datetime.datetime.now().astimezone()
        ts_human = now.strftime("%Y-%m-%d %H:%M:%S.") + f"{now.microsecond // 1000:03d} " + (now.tzname() or "")
        ts_iso = now.isoformat(timespec="milliseconds")
        uptime_s = round(time.monotonic() - self._start_mono, 3)
        th = threading.current_thread().name
        msg_str = str(msg)
        line = f"{ts_human.strip()} [{lvl_name:<5}] [{th}] [{tag}] {msg_str}"
        if data:
            try:
                kv = " ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in data.items())
                line_file = f"{line} | {kv}"
            except Exception:
                line_file = line
        else:
            line_file = line

        rec = {
            "ts": ts_iso,
            "epoch": round(time.time(), 3),
            "uptime_s": uptime_s,
            "level": lvl_name,
            "thread": th,
            "tag": tag,
            "event": event or tag.lower(),
            "msg": msg_str,
        }
        if data is not None:
            rec["data"] = data

        with self._lock:
            try:
                print(line, file=sys.stderr, flush=True)
            except Exception:
                pass
            if self._log_file is not None and not self._closed:
                try:
                    self._log_file.write(line_file + "\n")
                    self._log_file.flush()
                    if lvl_num >= 40:
                        os.fsync(self._log_file.fileno())
                except Exception:
                    pass
            if self._jsonl_file is not None and not self._closed:
                try:
                    self._jsonl_file.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    self._jsonl_file.flush()
                    if lvl_num >= 40:
                        os.fsync(self._jsonl_file.fileno())
                except Exception:
                    pass

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            for fh in (self._log_file, self._jsonl_file):
                if fh is not None:
                    try:
                        fh.flush()
                        os.fsync(fh.fileno())
                        fh.close()
                    except Exception:
                        pass


LOGGER = PermanentLogger()


def log(msg, level="INFO", tag=None, event=None, data=None):
    """Unified permanent logger: writes to .log, .jsonl, and stderr (keeps stdout pure)."""
    s = str(msg)
    if tag is None:
        if s.startswith("[") and "]" in s[:24]:
            tag = s[1:s.index("]")].upper()
            s = s[s.index("]") + 1:].lstrip()
        else:
            tag = "APP"
    LOGGER.emit(s, level=level, tag=tag, event=event, data=data)


def install_crash_hooks():
    def _sys_hook(exc_type, exc_value, exc_tb):
        tb_txt = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        LOGGER.emit(
            f"UNHANDLED_EXCEPTION {exc_type.__name__}: {exc_value}\n{tb_txt.rstrip()}",
            level="CRITICAL",
            tag="CRASH",
            event="unhandled_exception",
            data={"exc_type": exc_type.__name__, "exc_msg": str(exc_value)},
        )

    def _thread_hook(args):
        tb_txt = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        tname = args.thread.name if args.thread else "unknown"
        LOGGER.emit(
            f"THREAD_EXCEPTION ({tname}) {args.exc_type.__name__}: {args.exc_value}\n{tb_txt.rstrip()}",
            level="ERROR",
            tag="CRASH",
            event="thread_exception",
            data={"thread": tname, "exc_type": args.exc_type.__name__, "exc_msg": str(args.exc_value)},
        )

    sys.excepthook = _sys_hook
    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_hook
    atexit.register(LOGGER.close)


def audit_startup_environment(args):
    """Log complete startup environment, network IPs, GPU baseline, and Windows Firewall check."""
    script_path = os.path.abspath(__file__)
    script_sha = _file_sha256(script_path)
    ips = _list_local_ipv4s()
    env_data = {
        "run_id": LOGGER.run_id,
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "python_exe": sys.executable,
        "python_version": platform.python_version(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "hostname": socket.gethostname(),
        "cwd": os.getcwd(),
        "script_path": script_path,
        "script_sha256": script_sha,
        "argv": sys.argv,
        "local_ipv4s": ips,
        "log_path": LOGGER.log_path,
        "jsonl_path": LOGGER.jsonl_path,
    }
    log(
        f"Run started (pid={os.getpid()}, python={sys.executable}, ips={ips}, log={LOGGER.log_path})",
        level="INFO",
        tag="STARTUP",
        event="startup_env",
        data=env_data,
    )

    if os.name == "nt" and (args.http_port > 0 or args.listen_tcp):
        try:
            ps_cmd = (
                "$cat = (Get-NetConnectionProfile | Select-Object -ExpandProperty NetworkCategory) -join ','; "
                "$exe = '" + sys.executable.replace("'", "''") + "'; "
                "$rules = Get-NetFirewallApplicationFilter | Where-Object { $_.Program -ieq $exe } | ForEach-Object { "
                "  $r = $_ | Get-NetFirewallRule; "
                "  if ($r.Direction -eq 'Inbound' -and $r.Action -eq 'Allow' -and $r.Enabled -eq 'True') { $r.Profile.ToString() } "
                "}; "
                "Write-Output ('NETCAT=' + $cat); "
                "Write-Output ('PROFILES=' + (($rules | Select-Object -Unique) -join ','))"
            )
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=8,
                **_NO_WINDOW,
            )
            netcat = ""
            profiles = ""
            for ln in out.splitlines():
                if ln.startswith("NETCAT="):
                    netcat = ln.split("=", 1)[1].strip()
                elif ln.startswith("PROFILES="):
                    profiles = ln.split("=", 1)[1].strip()
            has_private = ("Private" in profiles) or ("Any" in profiles)
            if "Private" in netcat and not has_private:
                log(
                    f"FIREWALL_RISK: {sys.executable} has NO Inbound Allow rule for Private LAN "
                    f"(active_net={netcat}, allowed_profiles={profiles or 'NONE'})! LAN browsers may time out.",
                    level="WARN",
                    tag="NET",
                    event="firewall_risk",
                    data={"python_exe": sys.executable, "active_net": netcat, "allowed_profiles": profiles},
                )
            else:
                log(
                    f"Firewall check OK (active_net={netcat or 'unknown'}, allowed_profiles={profiles or 'default'})",
                    level="INFO",
                    tag="NET",
                    event="firewall_ok",
                    data={"python_exe": sys.executable, "active_net": netcat, "allowed_profiles": profiles},
                )
        except Exception as exc:
            log(f"Firewall self-audit skipped: {exc}", level="DEBUG", tag="NET", event="firewall_audit_skipped")


def default_home_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), ".avatar_live_stream_home")


def jarvis_dir():
    repo_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.dirname(repo_dir)


def default_ref_path():
    return os.path.join(jarvis_dir(), "wojciech_portrait.png")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def gguf_matches(path):
    return (
        os.path.isfile(path)
        and os.path.getsize(path) == AF_GGUF_BYTES
        and sha256_file(path) == AF_GGUF_SHA256
    )


def portrait_size(path):
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=p=0", path,
        ],
        text=True,
        **_NO_WINDOW,
    ).strip()
    width_s, height_s = out.split(",")[:2]
    return int(width_s), int(height_s)


def resolve_ref(explicit):
    path = os.path.abspath(explicit) if explicit else default_ref_path()
    if not os.path.isfile(path):
        raise SystemExit(
            "ERROR: portrait not found. Pass --ref <512x512 image> or place "
            "wojciech_portrait.png in the Jarvis folder beside this repository."
        )
    width, height = portrait_size(path)
    if (width, height) != (512, 512):
        raise SystemExit(f"ERROR: portrait must be 512x512, got {width}x{height}: {path}")
    return path


def home_paths(home):
    dll_name = "avatarforcing.dll" if os.name == "nt" else "libavatarforcing.so"
    return {
        "home": home,
        "ready": os.path.join(home, ".ready"),
        "src_dir": os.path.join(home, "src"),
        "build_dir": os.path.join(home, "build"),
        "dll": os.path.join(home, "build", dll_name),
        "gguf": os.path.join(home, "models", "avatarforcing-f16.gguf"),
    }


def is_home_ready(home):
    p = home_paths(home)
    if not (os.path.isfile(p["ready"]) and os.path.isfile(p["dll"]) and os.path.isfile(p["gguf"])):
        return False
    with open(p["ready"], "r", encoding="utf-8") as handle:
        stamp = json.load(handle)
    if stamp.get("commit") != AF_COMMIT:
        return False
    return gguf_matches(p["gguf"])


def find_cuda_bin():
    nvcc = shutil.which("nvcc")
    if nvcc:
        return os.path.dirname(os.path.abspath(nvcc))
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path and os.path.isfile(os.path.join(cuda_path, "bin", "nvcc.exe")):
        return os.path.join(cuda_path, "bin")
    candidates = sorted(
        glob.glob(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v*\bin\nvcc.exe"),
        reverse=True,
    )
    if candidates:
        return os.path.dirname(candidates[0])
    return None


def find_vcvars64():
    vswhere = os.path.join(
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        "Microsoft Visual Studio", "Installer", "vswhere.exe",
    )
    if os.path.isfile(vswhere):
        try:
            inst = subprocess.check_output(
                [
                    vswhere, "-latest", "-products", "*",
                    "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property", "installationPath",
                ],
                text=True,
            ).strip()
            if inst:
                bat = os.path.join(inst, "VC", "Auxiliary", "Build", "vcvars64.bat")
                if os.path.isfile(bat):
                    return bat
        except Exception:
            pass
    for year in ("2022", "2026", "2019"):
        for ed in ("BuildTools", "Community", "Professional", "Enterprise"):
            for root in (r"C:\Program Files (x86)", r"C:\Program Files"):
                bat = os.path.join(root, "Microsoft Visual Studio", year, ed, "VC", "Auxiliary", "Build", "vcvars64.bat")
                if os.path.isfile(bat):
                    return bat
    return None


# Windows: never flash a console window for background helper processes (nvidia-smi, ffmpeg, ffprobe, ...).
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}


def detect_cuda_arch():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
            stderr=subprocess.DEVNULL, text=True, timeout=5, **_NO_WINDOW,
        ).strip().splitlines()[0].strip()
        return out.replace(".", "")
    except Exception as exc:
        raise RuntimeError("nvidia-smi did not report a CUDA compute capability") from exc


def run_cmd(cmd, cwd=None, step="command", shell=False):
    log(f"[setup] {step}: {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
    rc = subprocess.call(cmd, cwd=cwd, shell=shell, stdout=sys.stderr, stderr=sys.stderr)
    if rc != 0:
        raise RuntimeError(f"{step} failed with exit code {rc}")


def download_file(url, dest_path, label):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    part_path = dest_path + ".part"
    log(f"[setup] Downloading {label} from {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "avatar-live-stream/1.0"})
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
                    log(f"  {label}: {pct}% ({got / 1e6:.1f}/{total / 1e6:.1f} MB)")
                    last_pct = pct
    os.replace(part_path, dest_path)
    log(f"[setup] Saved {dest_path} ({os.path.getsize(dest_path) / 1e6:.1f} MB)")


def bootstrap_home(home):
    """First-run build + model download from scratch into <home>."""
    p = home_paths(home)
    log(f"=== First-run setup: initializing {home} ===")

    missing = [t for t in ("git", "cmake", "ffmpeg", "nvidia-smi") if shutil.which(t) is None]
    if missing:
        raise RuntimeError(f"Missing required tools on PATH: {', '.join(missing)}")

    cuda_bin = find_cuda_bin()
    if not cuda_bin:
        raise RuntimeError("CUDA Toolkit (nvcc.exe) not found. Install CUDA 12.x first.")
    nvcc_exe = os.path.join(cuda_bin, "nvcc.exe" if os.name == "nt" else "nvcc").replace("\\", "/")

    vcvars = find_vcvars64() if os.name == "nt" else None
    if os.name == "nt" and not vcvars:
        raise RuntimeError("Visual Studio Build Tools (vcvars64.bat) not found.")

    os.makedirs(home, exist_ok=True)

    # 1. Clone AvatarForcing + ggml submodule at pinned commit
    if not os.path.isdir(os.path.join(p["src_dir"], ".git")):
        if os.path.isdir(p["src_dir"]):
            shutil.rmtree(p["src_dir"])
        run_cmd(["git", "clone", AF_REPO_URL, p["src_dir"]], step="clone avatarforcing.cpp")
    run_cmd(["git", "-C", p["src_dir"], "checkout", AF_COMMIT], step="checkout commit")
    run_cmd(
        ["git", "-C", p["src_dir"], "submodule", "update", "--init", "--recursive"],
        step="init ggml submodule",
    )

    # 2. Apply Win32 patch (idempotent check)
    if os.name == "nt":
        status = subprocess.check_output(
            ["git", "-C", p["src_dir"], "status", "--porcelain"], text=True
        ).strip()
        if not status:
            patch_bytes = gzip.decompress(base64.b64decode(WIN32_PATCH_GZ_B64))
            patch_file = os.path.join(home, "win32.patch")
            with open(patch_file, "wb") as f:
                f.write(patch_bytes)
            try:
                run_cmd(
                    ["git", "-C", p["src_dir"], "apply", "--whitespace=nowarn", patch_file],
                    step="apply Win32 patch",
                )
            finally:
                try:
                    os.remove(patch_file)
                except OSError:
                    pass
        else:
            log("[setup] Win32 patch already applied in src/")

    # 3. Build avatarforcing_shared (avatarforcing.dll) with CUDA
    arch = detect_cuda_arch()
    log(f"[setup] Detected GPU CUDA arch: sm_{arch}, nvcc={nvcc_exe}")
    if os.name == "nt":
        build_bat = os.path.join(home, "_build_af.bat")
        bat_content = (
            "@echo off\r\n"
            f'call "{vcvars}" || exit /b 1\r\n'
            f'cmake -S "{p["src_dir"]}" -B "{p["build_dir"]}" -G Ninja '
            f'-DCMAKE_BUILD_TYPE=Release '
            f'-DGGML_CUDA=ON '
            f'-DCMAKE_CUDA_ARCHITECTURES={arch} '
            f'-DCMAKE_CUDA_FLAGS=-allow-unsupported-compiler '
            f'-DCMAKE_CUDA_COMPILER="{nvcc_exe}" '
            f'-DAVATARFORCING_BUILD_SHARED=ON '
            f'-DAVATARFORCING_BUILD_CLI=OFF '
            f'-DAVATARFORCING_BUILD_TESTS=OFF || exit /b 1\r\n'
            f'cmake --build "{p["build_dir"]}" --target avatarforcing_shared -j || exit /b 1\r\n'
        )
        with open(build_bat, "w", encoding="ascii", newline="") as f:
            f.write(bat_content)
        try:
            run_cmd(["cmd", "/c", build_bat], step="build avatarforcing.dll (CUDA)")
        finally:
            try:
                os.remove(build_bat)
            except OSError:
                pass
    else:
        run_cmd([
            "cmake", "-S", p["src_dir"], "-B", p["build_dir"],
            "-DCMAKE_BUILD_TYPE=Release", "-DGGML_CUDA=ON",
            f"-DCMAKE_CUDA_ARCHITECTURES={arch}",
            "-DAVATARFORCING_BUILD_SHARED=ON", "-DAVATARFORCING_BUILD_CLI=OFF",
            "-DAVATARFORCING_BUILD_TESTS=OFF",
        ], step="configure avatarforcing")
        run_cmd(["cmake", "--build", p["build_dir"], "--target", "avatarforcing_shared", "-j"], step="build libavatarforcing")

    if not os.path.isfile(p["dll"]):
        raise RuntimeError(f"Expected shared library not produced: {p['dll']}")

    # 4. Download avatarforcing-f16.gguf and pin it by SHA-256
    if os.path.isfile(p["gguf"]) and not gguf_matches(p["gguf"]):
        os.remove(p["gguf"])
    if not gguf_matches(p["gguf"]):
        download_file(AF_GGUF_URL, p["gguf"], "avatarforcing-f16.gguf")
    if not gguf_matches(p["gguf"]):
        if os.path.isfile(p["gguf"]):
            os.remove(p["gguf"])
        raise RuntimeError(
            f"avatarforcing-f16.gguf SHA-256 mismatch; expected {AF_GGUF_SHA256}"
        )

    # 5. Write .ready stamp
    stamp = {
        "engine": "avatar_live_stream",
        "commit": AF_COMMIT,
        "cuda_arch": arch,
        "ready_at": datetime.datetime.now().isoformat(),
    }
    with open(p["ready"], "w", encoding="utf-8") as f:
        json.dump(stamp, f, indent=2)
    log(f"=== Setup complete: {home} is ready ===")


# ---------------------------------------------------------------------------
# GPU / Media Helpers
# ---------------------------------------------------------------------------
class VramMonitor(threading.Thread):
    """Bounded GPU telemetry sampler (util %, VRAM MiB, temp C) with zero unbounded growth."""

    def __init__(self, interval=2.0):
        super().__init__(daemon=True, name="GpuTelemetry")
        self.interval = max(0.5, float(interval))
        self.samples = []
        self.peak_vram_mib = None
        self.max_temp_c = None
        self.latest = {}
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()

    @staticmethod
    def read_full():
        try:
            out = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
                **_NO_WINDOW,
            )
            parts = [p.strip() for p in out.strip().splitlines()[0].split(",")]
            if len(parts) >= 4:
                return {
                    "gpu_util_pct": int(float(parts[0])),
                    "vram_used_mib": int(float(parts[1])),
                    "vram_total_mib": int(float(parts[2])),
                    "gpu_temp_c": int(float(parts[3])),
                }
        except Exception:
            pass
        return None

    def snapshot(self):
        with self._lock:
            return dict(self.latest)

    def run(self):
        while not self._stop_evt.is_set():
            snap = self.read_full()
            if snap is not None:
                v = snap["vram_used_mib"]
                t = snap["gpu_temp_c"]
                with self._lock:
                    self.latest = snap
                    if self.peak_vram_mib is None or v > self.peak_vram_mib:
                        self.peak_vram_mib = v
                    if self.max_temp_c is None or t > self.max_temp_c:
                        self.max_temp_c = t
                    if len(self.samples) < 60:
                        self.samples.append(v)
                    else:
                        self.samples[-1] = self.peak_vram_mib
                if t >= 82:
                    log(f"High GPU temperature: {t} C", level="WARN", tag="GPU", event="gpu_temp_high", data=snap)
            self._stop_evt.wait(self.interval)

    def stop(self):
        self._stop_evt.set()


class RuntimeHeartbeat(threading.Thread):
    """Logs a permanent structured health heartbeat every interval_s seconds."""

    def __init__(self, interval_s=5.0, vram_mon=None, get_http=None, get_pacer=None, get_tcp=None):
        super().__init__(daemon=True, name="Heartbeat")
        self.interval_s = max(1.0, float(interval_s))
        self.vram_mon = vram_mon
        self.get_http = get_http or (lambda: None)
        self.get_pacer = get_pacer or (lambda: None)
        self.get_tcp = get_tcp or (lambda: None)
        self._stop_evt = threading.Event()

    def run(self):
        while not self._stop_evt.wait(self.interval_s):
            gpu = self.vram_mon.snapshot() if self.vram_mon else {}
            rss_mb = _get_process_rss_mb()
            http_obj = self.get_http()
            pacer_obj = self.get_pacer()
            tcp_obj = self.get_tcp()
            h = http_obj.health() if http_obj is not None else {}
            p = pacer_obj.stats() if pacer_obj is not None else {}
            data = {
                "gpu_util_pct": gpu.get("gpu_util_pct"),
                "vram_mib": gpu.get("vram_used_mib"),
                "gpu_temp_c": gpu.get("gpu_temp_c"),
                "rss_mb": rss_mb,
                "viewers": h.get("viewers", 0),
                "http_frags": h.get("fragments_emitted", 0),
                "http_blocks_dropped": getattr(http_obj, "blocks_dropped", 0) if http_obj else 0,
                "audio_connected": bool(tcp_obj.is_connected) if tcp_obj else False,
                "tcp_rx_bytes": getattr(tcp_obj, "total_rx_bytes", 0) if tcp_obj else 0,
                "tcp_dropped_chunks": getattr(tcp_obj, "dropped_chunks", 0) if tcp_obj else 0,
                "pacer_mode": ("SPEECH" if p.get("in_speech") else "IDLE") if pacer_obj is not None else "LOCKSTEP",
                "pacer_blocks": p.get("blocks_emitted", 0),
                "speech_blocks": p.get("speech_blocks_emitted", 0),
                "eff_speech_fps": p.get("effective_speech_fps", 0.0),
                "hold_only_blocks": p.get("hold_only_speech_blocks", 0),
                "audio_q": p.get("audio_queue_depth", 0),
                "audio_drops": p.get("audio_chunks_dropped", 0),
                "max_tick_late_ms": p.get("max_tick_late_ms", 0.0),
            }
            summary_str = (
                f"mode={data['pacer_mode']} viewers={data['viewers']} audio={data['audio_connected']} "
                f"gpu={data['gpu_util_pct']}%/{data['vram_mib']}MiB/{data['gpu_temp_c']}C rss={rss_mb}MB "
                f"frags={data['http_frags']} speech_fps={data['eff_speech_fps']} "
                f"hold_only={data['hold_only_blocks']} tick_late={data['max_tick_late_ms']}ms "
                f"drops(tcp={data['tcp_dropped_chunks']},pacer={data['audio_drops']},http={data['http_blocks_dropped']})"
            )
            log(summary_str, level="INFO", tag="HEARTBEAT", event="heartbeat", data=data)

    def stop(self):
        self._stop_evt.set()


class PinkNoiseFloor:
    """Paul Kellet 3-pole pink noise generator at -50 dBFS to calm silent chunks."""
    def __init__(self, seed=108, rms_dbfs=-50.0):
        self.rng = random.Random(seed)
        self.b0 = self.b1 = self.b2 = 0.0
        # Target RMS amplitude (~0.00316 for -50 dBFS)
        self.gain = (10.0 ** (rms_dbfs / 20.0)) * 0.25

    def apply_if_silent(self, samples_f32, silence_dbfs=-48.0):
        n = len(samples_f32)
        if n == 0:
            return samples_f32
        # Always mix subtle continuous pink room-tone into wav2vec2 input (never the user's audio)
        # so TTS chunks containing mixed speech + exact 0x0000 digital-zero runs stay well-conditioned.
        out = array.array("f", samples_f32)
        g = self.gain
        b0, b1, b2 = self.b0, self.b1, self.b2
        rng = self.rng
        for i in range(n):
            w = rng.uniform(-1.0, 1.0)
            b0 = 0.99765 * b0 + w * 0.0990460
            b1 = 0.96300 * b1 + w * 0.2965164
            b2 = 0.57000 * b2 + w * 1.0526913
            pink = (b0 + b1 + b2 + w * 0.1848) * g
            out[i] += pink
        self.b0, self.b1, self.b2 = b0, b1, b2
        return out


# ---------------------------------------------------------------------------
# ctypes wrapper for avatarforcing.dll (C API v1)
# ---------------------------------------------------------------------------
class AvatarForcingLib:
    def __init__(self, dll_path):
        self._dll_handles = []
        if os.name == "nt":
            cuda_bin = find_cuda_bin()
            if cuda_bin and os.path.isdir(cuda_bin):
                self._dll_handles.append(os.add_dll_directory(cuda_bin))
            dll_dir = os.path.dirname(os.path.abspath(dll_path))
            if os.path.isdir(dll_dir):
                self._dll_handles.append(os.add_dll_directory(dll_dir))

        lib = ctypes.CDLL(dll_path)
        self.lib = lib

        lib.avatarforcing_abi_version.argtypes = []
        lib.avatarforcing_abi_version.restype = ctypes.c_int

        lib.avatarforcing_load.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
        lib.avatarforcing_load.restype = ctypes.c_void_p

        lib.avatarforcing_free.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_free.restype = None

        lib.avatarforcing_last_error.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_last_error.restype = ctypes.c_char_p

        lib.avatarforcing_free_string.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_free_string.restype = None

        lib.avatarforcing_info_json.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_info_json.restype = ctypes.c_void_p

        lib.avatarforcing_session_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        lib.avatarforcing_session_open.restype = ctypes.c_void_p

        lib.avatarforcing_session_push_phrase.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_int, ctypes.c_int, ctypes.c_int64,
        ]
        lib.avatarforcing_session_push_phrase.restype = ctypes.c_int64

        lib.avatarforcing_session_step.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_step.restype = ctypes.c_int64

        lib.avatarforcing_session_frames_ready.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_frames_ready.restype = ctypes.c_int

        lib.avatarforcing_session_pull_frames.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        lib.avatarforcing_session_pull_frames.restype = ctypes.c_int

        lib.avatarforcing_session_interrupt.argtypes = [ctypes.c_void_p, ctypes.c_int64]
        lib.avatarforcing_session_interrupt.restype = ctypes.c_int64

        lib.avatarforcing_session_reanchor.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_reanchor.restype = ctypes.c_int64

        lib.avatarforcing_session_stats_json.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_stats_json.restype = ctypes.c_void_p

        lib.avatarforcing_session_close.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_close.restype = None

        abi = lib.avatarforcing_abi_version()
        if abi != AVATARFORCING_ABI_VERSION:
            raise RuntimeError(f"Unsupported avatarforcing ABI version {abi} (expected {AVATARFORCING_ABI_VERSION})")

    def take_string(self, ptr):
        if not ptr:
            return None
        try:
            return ctypes.string_at(ptr).decode("utf-8", errors="replace")
        finally:
            self.lib.avatarforcing_free_string(ptr)

    def last_error(self, ctx):
        raw = self.lib.avatarforcing_last_error(ctx)
        return raw.decode("utf-8", errors="replace") if raw else ""

    def load(self, gguf_path, options_dict):
        err_ptr = ctypes.c_void_p(0)
        opts_b = json.dumps(options_dict).encode("utf-8")
        ctx = self.lib.avatarforcing_load(gguf_path.encode("utf-8"), opts_b, ctypes.byref(err_ptr))
        if not ctx:
            msg = self.take_string(err_ptr.value) or "unknown error"
            raise RuntimeError(f"avatarforcing_load failed: {msg}")
        return ctx

    def info(self, ctx):
        s = self.take_string(self.lib.avatarforcing_info_json(ctx))
        return json.loads(s) if s else {}

    def open_session(self, ctx, portrait_path, options_dict):
        opts_b = json.dumps(options_dict).encode("utf-8")
        sess = self.lib.avatarforcing_session_open(ctx, portrait_path.encode("utf-8"), opts_b)
        if not sess:
            raise RuntimeError(f"avatarforcing_session_open failed: {self.last_error(ctx)}")
        return sess

    def push_phrase(self, ctx, sess, samples_f32, sample_rate=16000, at_frame=-1):
        n = len(samples_f32)
        if n == 0:
            return -1
        buf_addr, _ = samples_f32.buffer_info()
        c_ptr = ctypes.cast(buf_addr, ctypes.POINTER(ctypes.c_float))
        rc = self.lib.avatarforcing_session_push_phrase(sess, c_ptr, n, sample_rate, at_frame)
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_push_phrase failed: {self.last_error(ctx)}")
        return int(rc)

    def step(self, ctx, sess):
        rc = int(self.lib.avatarforcing_session_step(sess))
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_step failed: {self.last_error(ctx)}")
        return rc

    def frames_ready(self, sess):
        return int(self.lib.avatarforcing_session_frames_ready(sess))

    def pull_frames(self, ctx, sess, dst_buf, max_frames):
        rc = int(self.lib.avatarforcing_session_pull_frames(sess, dst_buf, max_frames))
        if rc < 0:
            raise RuntimeError(f"avatarforcing_session_pull_frames failed: {self.last_error(ctx)}")
        return rc

    def reanchor(self, ctx, sess):
        rc = int(self.lib.avatarforcing_session_reanchor(sess))
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_reanchor failed: {self.last_error(ctx)}")
        return rc

    def stats(self, sess):
        s = self.take_string(self.lib.avatarforcing_session_stats_json(sess))
        return json.loads(s) if s else {}


# ---------------------------------------------------------------------------
# Unified Audio Chunk Streamer (WAV file OR stdin PCM -> same 16kHz s16le chunks)
# ---------------------------------------------------------------------------
def iter_pcm_chunks(args, sample_rate=16000):
    chunk_samples = max(160, int(sample_rate * args.chunk_ms / 1000.0))
    chunk_bytes = chunk_samples * 2  # int16 mono

    if args.stream_wav:
        if not os.path.isfile(args.stream_wav):
            raise RuntimeError(f"Audio file not found: {args.stream_wav}")
        cmd = [
            "ffmpeg", "-v", "error", "-i", args.stream_wav,
            "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "1", "-ar", str(sample_rate),
            "pipe:1",
        ]
        loop = bool(getattr(args, "loop", False))
        t_stream0 = time.perf_counter()
        sent_samples = 0
        while True:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_NO_WINDOW)
            try:
                while True:
                    data = proc.stdout.read(chunk_bytes)
                    if not data:
                        break
                    if args.realtime:
                        sent_samples += len(data) // 2
                        target = t_stream0 + (sent_samples / float(sample_rate))
                        delay = target - time.perf_counter()
                        if delay > 0:
                            time.sleep(delay)
                    yield data
            finally:
                proc.stdout.close()
                rc = proc.wait()
                if rc != 0:
                    err = proc.stderr.read().decode("utf-8", errors="replace")
                    raise RuntimeError(f"ffmpeg wav decode failed ({rc}): {err}")
            if not loop:
                break
    elif args.stdin_pcm:
        stream = sys.stdin.buffer
        while True:
            data = stream.read(chunk_bytes)
            if not data:
                break
            yield data
    else:
        raise RuntimeError("Specify either --stream-wav <file> or --stdin-pcm.")


def pcm16_bytes_to_f32(raw_bytes):
    # Trim odd trailing byte if any
    if len(raw_bytes) & 1:
        raw_bytes = raw_bytes[:-1]
    s16 = array.array("h")
    s16.frombytes(raw_bytes)
    scale = 1.0 / 32768.0
    return array.array("f", (v * scale for v in s16))


def parse_host_port(spec):
    spec = str(spec).strip()
    if ":" in spec:
        host, port_s = spec.rsplit(":", 1)
        host = host.strip() or "0.0.0.0"
    else:
        host, port_s = "0.0.0.0", spec
    try:
        port = int(port_s)
    except ValueError as e:
        raise ValueError(f"Invalid TCP port in --listen-tcp {spec!r}") from e
    if not (1 <= port <= 65535):
        raise ValueError(f"TCP port out of range (1..65535): {port}")
    return host, port


def pcm16_rms_dbfs(raw_bytes):
    if not raw_bytes:
        return -120.0
    if not any(raw_bytes):
        return -120.0
    if len(raw_bytes) & 1:
        raw_bytes = raw_bytes[:-1]
    s16 = array.array("h")
    s16.frombytes(raw_bytes)
    n = len(s16)
    if n == 0:
        return -120.0
    acc = 0.0
    for v in s16:
        acc += v * v
    mean_sq = acc / (n * 1073741824.0)  # 32768.0 ** 2
    if mean_sq <= 1e-12:
        return -120.0
    return 10.0 * math.log10(mean_sq)


class TcpPcmReceiver(threading.Thread):
    """Dedicated raw TCP PCM listener + bounded chunk queue (pure stdlib).

    Accepts one sender at a time, continuously drains the socket even while
    the GPU is busy, slices strictly on complete even-byte phrase chunks
    (never dropping odd mid-stream bytes), tags silence via RMS dBFS, and
    emits clean DISCONNECT sentinels so the GPU model stays warm across
    reconnects.
    """

    def __init__(
        self,
        host,
        port,
        phrase_bytes_target,
        tcp_timeout=5.0,
        max_chunks=20,
        silence_dbfs=-48.0,
        max_connections=0,
        on_chunk_cb=None,
        skip_silent_queue=False,
    ):
        super().__init__(daemon=True, name="TcpPcmReceiver")
        self.on_chunk_cb = on_chunk_cb
        self.skip_silent_queue = bool(skip_silent_queue)
        if phrase_bytes_target <= 0 or (phrase_bytes_target & 1):
            raise ValueError(f"phrase_bytes_target must be a positive even integer, got {phrase_bytes_target}")
        self.host = host
        self.port = port
        self.phrase_bytes_target = phrase_bytes_target
        self.tcp_timeout = max(0.5, float(tcp_timeout))
        self.max_chunks = max(1, int(max_chunks))
        self.silence_dbfs = float(silence_dbfs)
        self.max_connections = max(0, int(max_connections))

        self._cond = threading.Condition()
        self._queue = collections.deque()
        self._chunk_count = 0
        self._stop_ev = threading.Event()
        self.ready_event = threading.Event()
        self.bind_error = None
        self.bound_addr = None

        self.is_connected = False
        self.finished = False
        self.dropped_chunks = 0
        self.dropped_speech_chunks = 0
        self.dropped_silent_chunks = 0
        self.total_rx_bytes = 0
        self.total_connections = 0
        self._srv = None

    def stop(self):
        self._stop_ev.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass
        with self._cond:
            self._cond.notify_all()

    def _enqueue_chunk(self, pcm_bytes, is_silent):
        if self.on_chunk_cb is not None:
            try:
                self.on_chunk_cb(pcm_bytes, is_silent)
            except Exception as exc:
                log(f"[tcp] on_chunk_cb error: {exc}")
        if self.skip_silent_queue and is_silent:
            return
        with self._cond:
            if self._chunk_count >= self.max_chunks:
                # Prefer dropping the oldest silent chunk before dropping speech
                drop_idx = None
                for i, item in enumerate(self._queue):
                    if item[0] == "CHUNK" and item[2]:
                        drop_idx = i
                        break
                if drop_idx is None:
                    for i, item in enumerate(self._queue):
                        if item[0] == "CHUNK":
                            drop_idx = i
                            break
                if drop_idx is not None:
                    dropped = self._queue[drop_idx]
                    del self._queue[drop_idx]
                    self._chunk_count -= 1
                    self.dropped_chunks += 1
                    if dropped[2]:
                        self.dropped_silent_chunks += 1
                    else:
                        self.dropped_speech_chunks += 1
                    log(
                        f"Receive queue full ({self.max_chunks} chunks): "
                        f"dropped oldest {'silent' if dropped[2] else 'SPEECH'} chunk "
                        f"(total dropped={self.dropped_chunks})",
                        level="WARN",
                        tag="TCP",
                        event="tcp_queue_drop",
                        data={
                            "max_chunks": self.max_chunks,
                            "dropped_type": "silent" if dropped[2] else "speech",
                            "total_dropped": self.dropped_chunks,
                            "dropped_speech": self.dropped_speech_chunks,
                            "dropped_silent": self.dropped_silent_chunks,
                        },
                    )
            self._queue.append(("CHUNK", pcm_bytes, is_silent))
            self._chunk_count += 1
            self._cond.notify()

    def _enqueue_event(self, kind, payload):
        with self._cond:
            self._queue.append((kind, payload))
            self._cond.notify()

    def pop_event(self, timeout=0.4):
        with self._cond:
            if not self._queue and not self._stop_ev.is_set() and not self.finished:
                self._cond.wait(timeout=timeout)
            if not self._queue:
                return None
            item = self._queue.popleft()
            if item[0] == "CHUNK":
                self._chunk_count -= 1
            return item

    def has_pending_chunks(self):
        with self._cond:
            return self._chunk_count > 0

    def run(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv = srv
        try:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((self.host, self.port))
            srv.listen(2)
            srv.settimeout(0.25)
            self.bound_addr = srv.getsockname()
        except Exception as e:
            self.bind_error = e
            self.finished = True
            self.ready_event.set()
            with self._cond:
                self._cond.notify_all()
            return

        self.ready_event.set()
        conn_id = 0
        try:
            while not self._stop_ev.is_set():
                if self.max_connections > 0 and conn_id >= self.max_connections:
                    break
                try:
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop_ev.is_set():
                        break
                    raise

                conn_id += 1
                self.total_connections = conn_id
                self.is_connected = True
                try:
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except OSError:
                    pass
                try:
                    conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                except OSError:
                    pass
                conn.settimeout(self.tcp_timeout)
                conn_t0 = time.perf_counter()
                log(
                    f"Client #{conn_id} connected from {addr[0]}:{addr[1]}",
                    level="INFO",
                    tag="TCP",
                    event="tcp_client_connect",
                    data={"conn_id": conn_id, "remote_ip": addr[0], "remote_port": addr[1]},
                )

                buf = bytearray()
                conn_bytes = 0
                conn_chunks = 0
                conn_speech = 0
                conn_silent = 0
                conn_dt_ms_min = None
                conn_dt_ms_max = 0.0
                conn_q_max = 0
                conn_anomalies = 0
                prev_chunk_t = conn_t0
                reason = "eof"
                last_rx_t = conn_t0

                try:
                    while not self._stop_ev.is_set():
                        try:
                            rlist, _, _ = select.select([srv, conn], [], [], 0.25)
                        except (OSError, ValueError):
                            reason = "socket_closed"
                            break

                        if srv in rlist:
                            try:
                                extra, extra_addr = srv.accept()
                                log(
                                    f"[tcp] Rejecting extra client {extra_addr[0]}:{extra_addr[1]} "
                                    f"(sender #{conn_id} already active)"
                                )
                                extra.close()
                            except OSError:
                                pass

                        if conn in rlist:
                            try:
                                data = conn.recv(4096)
                            except socket.timeout:
                                reason = f"timeout({self.tcp_timeout:.1f}s)"
                                break
                            except OSError as e:
                                reason = f"error({e})"
                                break
                            if not data:
                                reason = "eof"
                                break

                            last_rx_t = time.perf_counter()
                            conn_bytes += len(data)
                            self.total_rx_bytes += len(data)
                            buf.extend(data)

                            while len(buf) >= self.phrase_bytes_target:
                                piece = bytes(buf[: self.phrase_bytes_target])
                                del buf[: self.phrase_bytes_target]
                                now_c = time.perf_counter()
                                dt_ms = (now_c - prev_chunk_t) * 1000.0
                                prev_chunk_t = now_c
                                rms = pcm16_rms_dbfs(piece)
                                is_silent = rms < self.silence_dbfs
                                zero_pairs = piece.count(b"\x00\x00")
                                zero_ratio = round(zero_pairs / max(1, len(piece) // 2), 3)
                                conn_chunks += 1
                                if conn_chunks > 1:
                                    conn_dt_ms_min = dt_ms if conn_dt_ms_min is None else min(conn_dt_ms_min, dt_ms)
                                    conn_dt_ms_max = max(conn_dt_ms_max, dt_ms)
                                if is_silent:
                                    conn_silent += 1
                                else:
                                    conn_speech += 1
                                self._enqueue_chunk(piece, is_silent)
                                with self._cond:
                                    q_depth = self._chunk_count
                                conn_q_max = max(conn_q_max, q_depth)
                                phrase_ms_exp = (self.phrase_bytes_target / 2.0) / 16.0
                                is_anom = (conn_chunks > 1 and (dt_ms > phrase_ms_exp * 1.45 or dt_ms < phrase_ms_exp * 0.55)) or (q_depth >= 3)
                                if is_anom:
                                    conn_anomalies += 1
                                log(
                                    f"TCP chunk #{conn_chunks} dt={dt_ms:.1f}ms rms={rms:.1f}dBFS zero={zero_ratio:.2f} q={q_depth}",
                                    level="WARN" if is_anom else "DEBUG",
                                    tag="TCP",
                                    event="tcp_chunk",
                                    data={
                                        "conn_id": conn_id,
                                        "chunk_idx": conn_chunks,
                                        "dt_ms": round(dt_ms, 1),
                                        "rms_dbfs": round(rms, 1),
                                        "is_silent": is_silent,
                                        "zero_ratio": zero_ratio,
                                        "queue_depth": q_depth,
                                    },
                                )
                        else:
                            if (time.perf_counter() - last_rx_t) >= self.tcp_timeout:
                                reason = f"timeout({self.tcp_timeout:.1f}s)"
                                break
                finally:
                    tail_bytes = len(buf)
                    buf.clear()
                    self.is_connected = False
                    try:
                        conn.close()
                    except OSError:
                        pass
                    conn_dur_s = max(0.001, time.perf_counter() - conn_t0)
                    avg_bps = conn_bytes / conn_dur_s
                    rt_ratio = avg_bps / 32000.0
                    self._enqueue_event(
                        "DISCONNECT",
                        {
                            "conn_id": conn_id,
                            "addr": f"{addr[0]}:{addr[1]}",
                            "reason": reason,
                            "duration_s": round(conn_dur_s, 2),
                            "bytes": conn_bytes,
                            "avg_Bps": round(avg_bps, 1),
                            "rt_ratio": round(rt_ratio, 3),
                            "tail_discarded_bytes": tail_bytes,
                            "chunks": conn_chunks,
                            "speech_chunks": conn_speech,
                            "silent_chunks": conn_silent,
                            "dt_ms_min": round(conn_dt_ms_min, 1) if conn_dt_ms_min is not None else None,
                            "dt_ms_max": round(conn_dt_ms_max, 1),
                            "max_queue_depth": conn_q_max,
                            "timing_anomalies": conn_anomalies,
                        },
                    )
        finally:
            self.finished = True
            try:
                srv.close()
            except OSError:
                pass
            with self._cond:
                self._cond.notify_all()



# ---------------------------------------------------------------------------
# Built-in Synced fMP4 over HTTP Live Viewer (--http-port)
# ---------------------------------------------------------------------------
def _read_exact(stream, n):
    """Read exactly n bytes from a binary stream, or return b'' on EOF."""
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            return b""
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _extract_avcc_codec(moov_bytes):
    """Extract exact ISO BMFF avc1.XXXXXX codec string from a moov box's avcC atom."""
    idx = moov_bytes.find(b"avcC")
    if idx < 0 or idx + 8 >= len(moov_bytes):
        return "avc1.42c01e"
    profile = moov_bytes[idx + 5]
    compat = moov_bytes[idx + 6]
    level = moov_bytes[idx + 7]
    return f"avc1.{profile:02x}{compat:02x}{level:02x}"


def _build_viewer_html(codecs_str):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Avatar Live</title>
<style>
  html,body{{margin:0;padding:0;background:#0e0f12;color:#e8eaed;font-family:system-ui,-apple-system,sans-serif;height:100%;display:flex;align-items:center;justify-content:center}}
  .wrap{{display:flex;flex-direction:column;align-items:center;gap:14px;padding:16px;width:min(560px,94vw);box-sizing:border-box}}
  .caption-box{{width:min(512px,92vw);min-height:60px;padding:12px 16px;box-sizing:border-box;background:#181b22;border:1px solid #2b3140;border-radius:12px;display:flex;align-items:center;justify-content:center;text-align:center;box-shadow:0 4px 16px rgba(0,0,0,.35)}}
  .caption-text{{font-size:17px;line-height:1.35;font-weight:500;color:#f8fafc;word-wrap:break-word}}
  .caption-text.idle{{color:#64748b;font-weight:400;font-style:italic}}
  video{{width:min(512px,92vw);height:min(512px,92vw);background:#000;border-radius:14px;box-shadow:0 10px 36px rgba(0,0,0,.65);display:block}}
  .bar{{display:flex;align-items:center;gap:14px}}
  button{{background:#2563eb;color:#fff;border:0;border-radius:10px;padding:12px 22px;font-size:16px;font-weight:600;cursor:pointer}}
  button.unmuted{{background:#334155}}
  .status{{display:flex;align-items:center;gap:7px;font-size:14px;color:#cbd5e1}}
  .dot{{width:10px;height:10px;border-radius:50%;background:#f59e0b}}
  .dot.live{{background:#22c55e}}
  .dot.err{{background:#ef4444}}
</style>
</head>
<body>
<div class="wrap">
  <div class="caption-box"><div id="cap" class="caption-text idle">Waiting for speech...</div></div>
  <video id="v" autoplay muted playsinline controls></video>
  <div class="bar">
    <button id="btn" type="button">Enable Sound</button>
    <span class="status"><span id="dot" class="dot"></span><span id="st">Connecting...</span></span>
  </div>
</div>
<script>
const DEFAULT_CODECS = "{codecs_str}"; // video/mp4; codecs="{codecs_str}"
const v = document.getElementById("v");
const btn = document.getElementById("btn");
const dot = document.getElementById("dot");
const st = document.getElementById("st");
const cap = document.getElementById("cap");
let lastCapSeq = -1;
async function pollCaption() {{
  try {{
    const r = await fetch("/caption", {{ cache: "no-store" }});
    if (!r.ok) return;
    const d = await r.json();
    if (d && d.seq !== lastCapSeq) {{
      lastCapSeq = d.seq;
      const t = (d.text || "").trim();
      if (t) {{
        cap.textContent = t;
        cap.classList.remove("idle");
      }} else {{
        cap.textContent = "Waiting for speech...";
        cap.classList.add("idle");
      }}
    }}
  }} catch (_) {{}}
}}
setInterval(pollCaption, 200);
pollCaption();

function syncBtn() {{
  btn.textContent = v.muted ? "Enable Sound" : "Mute";
  btn.classList.toggle("unmuted", !v.muted);
}}
btn.addEventListener("click", () => {{ v.muted = !v.muted; v.play().catch(() => {{}}); syncBtn(); }});
v.addEventListener("volumechange", syncBtn);
syncBtn();

function setStatus(text, cls) {{ st.textContent = text; dot.className = "dot" + (cls ? " " + cls : ""); }}
function sendLog(ev, detail) {{
  try {{
    const payload = JSON.stringify({{ event: ev, detail: detail || {{}}, t: Date.now() }});
    if (navigator.sendBeacon) {{
      navigator.sendBeacon("/client-log", new Blob([payload], {{ type: "application/json" }}));
    }} else {{
      fetch("/client-log", {{ method: "POST", body: payload, headers: {{ "Content-Type": "application/json" }}, keepalive: true }}).catch(() => {{}});
    }}
  }} catch (_) {{}}
}}
let waitStart = null;
let firstFrameLogged = false;
v.addEventListener("playing", () => {{
  const d = {{ muted: v.muted, currentTime: Number(v.currentTime.toFixed(2)) }};
  if (waitStart !== null) {{
    d.wait_ms = Math.round(performance.now() - waitStart);
    waitStart = null;
    sendLog("waiting_end", d);
  }} else if (!firstFrameLogged) {{
    firstFrameLogged = true;
    sendLog("first_frame", d);
  }} else {{
    sendLog("playing", d);
  }}
}});
v.addEventListener("waiting", () => {{
  waitStart = performance.now();
  const end = v.buffered.length ? v.buffered.end(v.buffered.length - 1) : 0;
  sendLog("waiting_start", {{ currentTime: Number(v.currentTime.toFixed(2)), buf_ahead_s: Number((end - v.currentTime).toFixed(2)) }});
}});
v.addEventListener("stalled", () => sendLog("stalled", {{ currentTime: Number(v.currentTime.toFixed(2)) }}));
v.addEventListener("error", () => sendLog("video_error", {{ code: v.error ? v.error.code : null, msg: v.error ? v.error.message : "" }}));
btn.addEventListener("click", () => sendLog(v.muted ? "mute" : "unmute", {{ muted: v.muted }}));
let rvfcGaps = [];
let rvfcLastTs = null;
let rvfcFrames = 0;
let rvfcJank = 0;
let rvfcWindowStart = performance.now();
function onVideoFrame(now, meta) {{
  if (rvfcLastTs !== null) {{
    const gap = now - rvfcLastTs;
    if (gap > 0 && gap < 5000) {{
      rvfcGaps.push(gap);
      if (gap > 60.0) rvfcJank++;
    }}
  }}
  rvfcLastTs = now;
  rvfcFrames++;
  if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(onVideoFrame);
}}
if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(onVideoFrame);

setInterval(() => {{
  if (v.buffered.length > 0) {{
    const end = v.buffered.end(v.buffered.length - 1);
    const q = v.getVideoPlaybackQuality ? v.getVideoPlaybackQuality() : null;
    const now = performance.now();
    const winS = Math.max(0.1, (now - rvfcWindowStart) / 1000.0);
    const presFps = Number((rvfcFrames / winS).toFixed(2));
    let maxGap = null, p95Gap = null;
    if (rvfcGaps.length > 0) {{
      rvfcGaps.sort((a, b) => a - b);
      maxGap = Number(rvfcGaps[rvfcGaps.length - 1].toFixed(1));
      p95Gap = Number(rvfcGaps[Math.min(rvfcGaps.length - 1, Math.floor(rvfcGaps.length * 0.95))].toFixed(1));
    }}
    sendLog("client_stats", {{
      buf_ahead_s: Number((end - v.currentTime).toFixed(2)),
      paused: v.paused,
      muted: v.muted,
      presented_fps: presFps,
      max_frame_gap_ms: maxGap,
      p95_frame_gap_ms: p95Gap,
      jank_frames: rvfcJank,
      dropped_frames: q ? q.droppedVideoFrames : null,
      total_frames: q ? q.totalVideoFrames : null,
    }});
    rvfcGaps = [];
    rvfcFrames = 0;
    rvfcJank = 0;
    rvfcWindowStart = now;
  }}
}}, 5000);

async function startStream() {{
  setStatus("Connecting...", "");
  let abortCtrl = new AbortController();
  try {{
    const res = await fetch("/stream.mp4", {{ cache: "no-store", signal: abortCtrl.signal }});
    if (!res.ok || !res.body) throw new Error("HTTP " + res.status);
    const codecs = res.headers.get("X-Avatar-Codecs") || DEFAULT_CODECS;
    const mime = 'video/mp4; codecs="' + codecs + '"';
    if (!window.MediaSource || !MediaSource.isTypeSupported(mime)) {{
      setStatus("Unsupported: " + mime, "err");
      return;
    }}
    const ms = new MediaSource();
    v.src = URL.createObjectURL(ms);
    await new Promise((resolve) => ms.addEventListener("sourceopen", resolve, {{ once: true }}));
    const sb = ms.addSourceBuffer(mime);
    const q = [];
    let readerDone = false;

    function pump() {{
      if (sb.updating || ms.readyState !== "open") return;
      if (v.buffered.length > 0) {{
        const start = v.buffered.start(0);
        const end = v.buffered.end(v.buffered.length - 1);
        if (end - start > 8.0 && v.currentTime - start > 4.0) {{
          try {{ sb.remove(start, v.currentTime - 4.0); return; }} catch (_) {{}}
        }}
        if (end - v.currentTime > 2.8) {{
          const lag = Number((end - v.currentTime).toFixed(2));
          try {{ v.currentTime = end - 0.90; sendLog("seek_live_edge", {{ lag_s: lag }}); }} catch (_) {{}}
        }}
      }}
      if (q.length > 0) {{
        const chunk = q.shift();
        try {{ sb.appendBuffer(chunk); }} catch (_) {{ abortCtrl.abort(); }}
      }}
    }}
    sb.addEventListener("updateend", pump);
    const reader = res.body.getReader();
    setStatus("Live", "live");
    v.play().catch(() => {{}});
    while (!readerDone) {{
      const {{ value, done }} = await reader.read();
      if (done) {{ readerDone = true; break; }}
      if (value && value.byteLength > 0) {{
        if (q.length > 24) q.splice(0, q.length - 12);
        q.push(value);
        pump();
      }}
    }}
  }} catch (_) {{
    abortCtrl.abort();
  }}
  sendLog("stream_reconnect", {{}});
  setStatus("Reconnecting...", "err");
  setTimeout(startStream, 1000);
}}
startStream();
</script>
</body>
</html>
"""


class _ViewerClient:
    _next_id = 0
    _id_lock = threading.Lock()

    def __init__(self, remote_addr=None, maxlen=12):
        with _ViewerClient._id_lock:
            _ViewerClient._next_id += 1
            self.viewer_id = _ViewerClient._next_id
        self.remote_addr = remote_addr or ("?", 0)
        self.connected_at = time.monotonic()
        self.maxlen = maxlen
        self.queue = collections.deque(maxlen=maxlen)
        self.cond = threading.Condition()
        self.closed = False
        self.frags_dropped = 0
        self.frags_sent = 0
        self.bytes_sent = 0

    def push(self, frag):
        with self.cond:
            if self.closed:
                return
            if len(self.queue) >= self.maxlen:
                self.frags_dropped += 1
                if self.frags_dropped == 1 or (self.frags_dropped % 25 == 0):
                    log(
                        f"Viewer #{self.viewer_id} ({self.remote_addr[0]}) slow: dropped {self.frags_dropped} fMP4 fragments",
                        level="WARN",
                        tag="VIEWER",
                        event="viewer_frag_drop",
                        data={"viewer_id": self.viewer_id, "remote_ip": self.remote_addr[0], "frags_dropped": self.frags_dropped},
                    )
            self.queue.append(frag)
            self.cond.notify()

    def close(self):
        with self.cond:
            self.closed = True
            self.cond.notify_all()

    def pop(self, timeout=1.0):
        with self.cond:
            if not self.queue and not self.closed:
                self.cond.wait(timeout=timeout)
            if self.queue:
                return self.queue.popleft()
            if self.closed:
                return None
            return b""


class Fmp4HttpStreamer:
    """
    Zero-disk-write, synced fMP4 over HTTP live viewer.
    Receives lockstep (rgb_block, pcm_block) pairs -> pipes to ffmpeg -> parses
    ISO BMFF boxes (ftyp+moov init + moof+mdat fragments) -> broadcasts to HTTP clients.
    """

    def __init__(
        self,
        host="0.0.0.0",
        port=8080,
        width=512,
        height=512,
        fps=25,
        sample_rate=16000,
        block_frames=10,
        encoder="auto",
        is_audio_connected_fn=None,
        record_mp4_path=None,
    ):
        self.host = host
        self.port = int(port)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.sample_rate = int(sample_rate)
        self.block_frames = int(block_frames)
        self.requested_encoder = encoder
        self.is_audio_connected_fn = is_audio_connected_fn or (lambda: False)
        self.record_mp4_path = record_mp4_path
        self._record_fp = None
        self._record_bytes = 0

        self.encoder_name, self._v_enc_args = self._select_encoder(encoder)
        self.codecs = "avc1.42c01e, mp4a.40.2"
        self.init_segment = None
        self.init_ready = threading.Event()
        self.latest_fragment = None
        self.fragments_emitted = 0
        self.frames_emitted = 0
        self.blocks_dropped = 0

        self._lock = threading.Lock()
        self._viewers = set()
        self._stop_event = threading.Event()
        self._video_write_q = queue.Queue(maxsize=8)
        self._audio_write_q = queue.Queue(maxsize=8)
        self._push_lock = threading.Lock()
        self._audio_srv = None
        self._audio_conn = None
        self._audio_ready = threading.Event()
        self._ff_proc = None
        self._httpd = None
        self._http_thread = None
        self._accept_thread = None
        self._video_writer_thread = None
        self._audio_writer_thread = None
        self._reader_thread = None
        self._stderr_thread = None
        self._ff_stderr_lines = collections.deque(maxlen=20)
        self._caption_lock = threading.Lock()
        self._caption_text = ""
        self._caption_rx_seq = 0
        self._caption_shown_seq = 0
        self._caption_pending = collections.deque()

    @staticmethod
    def _select_encoder(requested):
        nvenc_args = [
            "-c:v", "h264_nvenc",
            "-preset", "p1",
            "-tune", "ll",
            "-zerolatency", "1",
            "-profile:v", "main",
            "-g", "10",
            "-keyint_min", "10",
            "-bf", "0",
            "-b:v", "2500k",
            "-pix_fmt", "yuv420p",
        ]
        x264_args = [
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "zerolatency",
            "-profile:v", "baseline",
            "-g", "10",
            "-keyint_min", "10",
            "-bf", "0",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
        ]
        if requested == "x264":
            return "libx264", x264_args

        probe_cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=512x512:rate=25:duration=0.2",
            *nvenc_args,
            "-f", "mp4",
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            "pipe:1",
        ]
        p = subprocess.run(probe_cmd, capture_output=True, timeout=10, **_NO_WINDOW)
        if p.returncode == 0 and len(p.stdout) > 0:
            return "h264_nvenc", nvenc_args
        err_line = (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["unknown error"])[0]
        raise RuntimeError(f"Requested --http-encoder nvenc failed: {err_line}")

    def start(self):
        # 1. Bind ephemeral localhost TCP socket for ffmpeg raw PCM audio input
        self._audio_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._audio_srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._audio_srv.bind(("127.0.0.1", 0))
        self._audio_srv.listen(1)
        self._audio_srv.settimeout(15.0)
        audio_port = self._audio_srv.getsockname()[1]

        def _accept_audio():
            try:
                conn, _ = self._audio_srv.accept()
                try:
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except OSError:
                    pass
                self._audio_conn = conn
            except OSError as exc:
                log(f"[http] ffmpeg audio accept failed: {exc}")
            finally:
                self._audio_ready.set()

        self._accept_thread = threading.Thread(target=_accept_audio, daemon=True)
        self._accept_thread.start()

        # 2. Launch ffmpeg with audio on tcp://127.0.0.1:<port> (input 0) and rawvideo on pipe:0 (input 1)
        ff_cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-f", "s16le", "-ar", str(self.sample_rate), "-ac", "1", "-i", f"tcp://127.0.0.1:{audio_port}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.width}x{self.height}", "-r", str(self.fps), "-i", "pipe:0",
            "-map", "1:v:0", "-map", "0:a:0",
            *self._v_enc_args,
            "-c:a", "aac", "-b:a", "96k", "-ar", "48000", "-ac", "1",
            "-f", "mp4",
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            "-flush_packets", "1",
            "pipe:1",
        ]
        self._ff_proc = subprocess.Popen(
            ff_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            **_NO_WINDOW,
        )
        log(
            f"FFmpeg fMP4 encoder started (pid={self._ff_proc.pid}, encoder={self.encoder_name}, audio_port={audio_port})",
            level="INFO",
            tag="FFMPEG",
            event="ffmpeg_start",
            data={"pid": self._ff_proc.pid, "encoder": self.encoder_name, "audio_port": audio_port, "cmd": ff_cmd},
        )

        self._stderr_thread = threading.Thread(target=self._stderr_loop, daemon=True)
        self._stderr_thread.start()

        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()

        self._video_writer_thread = threading.Thread(target=self._video_writer_loop, daemon=True, name="Fmp4VideoWriter")
        self._audio_writer_thread = threading.Thread(target=self._audio_writer_loop, daemon=True, name="Fmp4AudioWriter")
        self._video_writer_thread.start()
        self._audio_writer_thread.start()

        # 3. Start built-in HTTP server (ThreadingHTTPServer)
        streamer = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):
                pass

            def do_POST(self):
                path = self.path.split("?", 1)[0]
                if path == "/client-log":
                    try:
                        clen = min(8192, int(self.headers.get("Content-Length", "0") or "0"))
                        raw = self.rfile.read(clen) if clen > 0 else b"{}"
                        payload = json.loads(raw.decode("utf-8", "replace"))
                    except Exception:
                        payload = {}
                    ev = str(payload.get("event", "client_event"))
                    detail = payload.get("detail", {})
                    lvl = "WARN" if ev in ("waiting_start", "stalled", "video_error", "stream_reconnect") else "INFO"
                    log(
                        f"Browser ({self.client_address[0]}) {ev}: {detail}",
                        level=lvl,
                        tag="BROWSER",
                        event=f"browser_{ev}",
                        data={"remote_ip": self.client_address[0], "browser_event": ev, "detail": detail},
                    )
                    self.send_response(204)
                    self.send_header("Connection", "close")
                    self.end_headers()
                    return
                if path == "/caption":
                    try:
                        clen = min(8192, int(self.headers.get("Content-Length", "0") or "0"))
                        raw = self.rfile.read(clen) if clen > 0 else b""
                        ct = (self.headers.get("Content-Type") or "").lower()
                        if "json" in ct or raw.lstrip().startswith(b"{"):
                            payload = json.loads(raw.decode("utf-8", "replace"))
                            txt = payload.get("text", "")
                            delay_ms = payload.get("delay_ms", 2200)
                        else:
                            txt = raw.decode("utf-8", "replace")
                            delay_ms = 2200
                        seq = streamer.set_caption(txt, delay_ms=delay_ms)
                        log(
                            f"Caption #{seq} (delay={delay_ms}ms): {str(txt).strip()[:140]!r}",
                            level="INFO",
                            tag="CAPTION",
                            event="caption_update",
                            data={"seq": seq, "delay_ms": int(delay_ms), "text": str(txt).strip()[:240], "remote_ip": self.client_address[0]},
                        )
                        body = json.dumps({"ok": True, "seq": seq}).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(body)))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.wfile.write(body)
                    except Exception as exc:
                        body = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
                        self.send_response(400)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(body)))
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.wfile.write(body)
                    return
                self.send_response(404)
                self.send_header("Connection", "close")
                self.end_headers()

            def do_GET(self):
                t_req = time.perf_counter()
                path = self.path.split("?", 1)[0]
                ua = self.headers.get("User-Agent", "")
                rip, rport = self.client_address[0], self.client_address[1]
                if path == "/" or path == "/index.html":
                    body = _build_viewer_html(streamer.codecs).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                    log(
                        f"GET {path} -> 200 ({len(body)} B) from {rip}:{rport}",
                        level="INFO",
                        tag="HTTP",
                        event="http_get",
                        data={"path": path, "status": 200, "bytes": len(body), "remote_ip": rip, "ua": ua[:120]},
                    )
                    return

                if path == "/caption":
                    body = json.dumps(streamer.get_caption()).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if path == "/health":
                    body = json.dumps(streamer.health()).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                    log(
                        f"GET /health -> 200 from {rip}:{rport} ({(time.perf_counter()-t_req)*1000:.1f} ms)",
                        level="DEBUG",
                        tag="HTTP",
                        event="http_health",
                        data={"remote_ip": rip},
                    )
                    return

                if path == "/stream.mp4":
                    viewer = _ViewerClient(remote_addr=(rip, rport), maxlen=12)
                    streamer._register_viewer(viewer)
                    disc_reason = "server_stop"
                    log(
                        f"Viewer #{viewer.viewer_id} connected to /stream.mp4 from {rip}:{rport}",
                        level="INFO",
                        tag="VIEWER",
                        event="viewer_connect",
                        data={"viewer_id": viewer.viewer_id, "remote_ip": rip, "remote_port": rport, "ua": ua[:120]},
                    )
                    try:
                        if not streamer.init_ready.wait(timeout=15.0):
                            disc_reason = "init_timeout_503"
                            msg = b"Stream initializing (no frames yet)"
                            self.send_response(503)
                            self.send_header("Content-Type", "text/plain")
                            self.send_header("Content-Length", str(len(msg)))
                            self.send_header("Connection", "close")
                            self.end_headers()
                            self.wfile.write(msg)
                            log(
                                f"Viewer #{viewer.viewer_id} ({rip}) got 503: fMP4 init not ready after 15s",
                                level="WARN",
                                tag="VIEWER",
                                event="viewer_503",
                                data={"viewer_id": viewer.viewer_id, "remote_ip": rip},
                            )
                            return

                        with streamer._lock:
                            init_seg = streamer.init_segment
                            latest_frag = streamer.latest_fragment
                            codecs_hdr = streamer.codecs

                        self.send_response(200)
                        self.send_header("Content-Type", "video/mp4")
                        self.send_header("Cache-Control", "no-store, no-cache")
                        self.send_header("X-Avatar-Codecs", codecs_hdr)
                        self.send_header("Connection", "close")
                        self.end_headers()

                        self.wfile.write(init_seg)
                        viewer.bytes_sent += len(init_seg)
                        if latest_frag is not None:
                            self.wfile.write(latest_frag)
                            viewer.bytes_sent += len(latest_frag)
                            viewer.frags_sent += 1
                        self.wfile.flush()

                        while not streamer._stop_event.is_set():
                            frag = viewer.pop(timeout=1.0)
                            if frag is None:
                                disc_reason = "viewer_closed"
                                break
                            if not frag:
                                continue
                            self.wfile.write(frag)
                            self.wfile.flush()
                            viewer.bytes_sent += len(frag)
                            viewer.frags_sent += 1
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError) as exc:
                        disc_reason = f"{type(exc).__name__}: {exc}"
                    finally:
                        dur_s = round(time.monotonic() - viewer.connected_at, 2)
                        streamer._unregister_viewer(viewer)
                        log(
                            f"Viewer #{viewer.viewer_id} disconnected from {rip}:{rport} "
                            f"(dur={dur_s}s, frags={viewer.frags_sent}, bytes={viewer.bytes_sent}, "
                            f"dropped={viewer.frags_dropped}, reason={disc_reason})",
                            level="INFO",
                            tag="VIEWER",
                            event="viewer_disconnect",
                            data={
                                "viewer_id": viewer.viewer_id,
                                "remote_ip": rip,
                                "duration_s": dur_s,
                                "frags_sent": viewer.frags_sent,
                                "bytes_sent": viewer.bytes_sent,
                                "frags_dropped": viewer.frags_dropped,
                                "reason": disc_reason,
                            },
                        )
                    return

                msg = b"Not Found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(msg)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(msg)
                log(
                    f"GET {path} -> 404 from {rip}:{rport}",
                    level="WARN",
                    tag="HTTP",
                    event="http_404",
                    data={"path": path, "remote_ip": rip},
                )

        class _ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        self._httpd = _ReusableThreadingHTTPServer((self.host, self.port), _Handler)
        self._http_thread = threading.Thread(target=self._httpd.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True)
        self._http_thread.start()
        log(f"HTTP LIVE VIEWER http://{self.host}:{self.port}/ (encoder={self.encoder_name})")

    def _register_viewer(self, viewer):
        with self._lock:
            self._viewers.add(viewer)

    def _unregister_viewer(self, viewer):
        viewer.close()
        with self._lock:
            self._viewers.discard(viewer)

    def viewer_count(self):
        with self._lock:
            return len(self._viewers)

    def set_caption(self, text, delay_ms=2200):
        txt = str(text or "").strip()
        d_ms = max(0, min(5000, int(delay_ms)))
        show_at = time.monotonic() + (d_ms / 1000.0)
        with self._caption_lock:
            self._caption_rx_seq += 1
            seq = self._caption_rx_seq
            if d_ms == 0:
                self._caption_pending.clear()
                self._caption_text = txt
                self._caption_shown_seq += 1
            else:
                self._caption_pending.append((show_at, txt))
        return seq

    def get_caption(self):
        now = time.monotonic()
        with self._caption_lock:
            while self._caption_pending and self._caption_pending[0][0] <= now:
                _, txt = self._caption_pending.popleft()
                self._caption_text = txt
                self._caption_shown_seq += 1
            return {"text": self._caption_text, "seq": self._caption_shown_seq}

    def health(self):
        with self._lock:
            out = {
                "encoder": self.encoder_name,
                "codecs": self.codecs,
                "init_ready": self.init_ready.is_set(),
                "viewers": len(self._viewers),
                "fragments_emitted": self.fragments_emitted,
                "frames_emitted": self.frames_emitted,
                "audio_client_connected": bool(self.is_audio_connected_fn()),
            }
        pfn = getattr(self, "pacer_stats_fn", None)
        if pfn is not None:
            out["pacer"] = pfn()
        return out

    def stats(self):
        h = self.health()
        h["listen"] = f"{self.host}:{self.port}"
        h["blocks_dropped"] = self.blocks_dropped
        return h

    def push_block(self, rgb_block_bytes, pcm_block_bytes):
        if self._stop_event.is_set():
            return
        dropped = False
        with self._push_lock:
            if self._video_write_q.full() or self._audio_write_q.full():
                # Drop the oldest item from BOTH queues so A/V stays paired.
                try:
                    self._video_write_q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._audio_write_q.get_nowait()
                except queue.Empty:
                    pass
                self.blocks_dropped += 1
                dropped = True
            try:
                self._video_write_q.put_nowait(rgb_block_bytes)
            except queue.Full:
                self.blocks_dropped += 1
                dropped = True
            try:
                self._audio_write_q.put_nowait(pcm_block_bytes)
            except queue.Full:
                self.blocks_dropped += 1
                dropped = True
        if dropped and (self.blocks_dropped == 1 or (self.blocks_dropped % 10 == 0)):
            log(
                f"HTTP ffmpeg write queue full: dropped paired block (total={self.blocks_dropped})",
                level="WARN",
                tag="HTTP",
                event="http_block_drop",
                data={"blocks_dropped": self.blocks_dropped},
            )

    def _stderr_loop(self):
        try:
            for line in self._ff_proc.stderr:
                txt = line.decode("utf-8", "replace").strip()
                if txt:
                    self._ff_stderr_lines.append(txt)
                    log(f"[http-ffmpeg] {txt}")
        except OSError:
            pass

    def _video_writer_loop(self):
        if self._ff_proc is None:
            log("[http] Video writer exiting: ffmpeg process missing.")
            return
        frame_bytes = self.width * self.height * 3
        while True:
            rgb_block = self._video_write_q.get()
            if rgb_block is None:
                break
            try:
                n_frames = max(1, len(rgb_block) // frame_bytes)
                for i in range(n_frames):
                    f_start = i * frame_bytes
                    self._ff_proc.stdin.write(rgb_block[f_start : f_start + frame_bytes])
                self._ff_proc.stdin.flush()
                with self._lock:
                    self.frames_emitted += n_frames
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                if not self._stop_event.is_set():
                    log(f"[http] ffmpeg video pipe write error: {exc}")
                break

    def _audio_writer_loop(self):
        self._audio_ready.wait(timeout=15.0)
        if self._audio_conn is None:
            log("[http] Audio writer exiting: ffmpeg audio socket did not connect.")
            return
        while True:
            pcm_block = self._audio_write_q.get()
            if pcm_block is None:
                break
            try:
                if pcm_block:
                    self._audio_conn.sendall(pcm_block)
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                if not self._stop_event.is_set():
                    log(f"[http] ffmpeg audio socket write error: {exc}")
                break

    def _reader_loop(self):
        stream = self._ff_proc.stdout
        ftyp_box = b""
        pending_moof = None
        while True:
            hdr = _read_exact(stream, 8)
            if not hdr:
                break
            size = struct.unpack(">I", hdr[:4])[0]
            btype = hdr[4:8]
            if size == 1:
                ext = _read_exact(stream, 8)
                if not ext:
                    break
                size = struct.unpack(">Q", ext)[0]
                payload = _read_exact(stream, size - 16)
                if len(payload) != size - 16:
                    break
                box = hdr + ext + payload
            elif size < 8:
                break
            else:
                payload = _read_exact(stream, size - 8)
                if len(payload) != size - 8:
                    break
                box = hdr + payload

            if btype == b"ftyp":
                ftyp_box = box
            elif btype == b"moov":
                avc_codec = _extract_avcc_codec(box)
                with self._lock:
                    self.codecs = f"{avc_codec}, mp4a.40.2"
                    self.init_segment = ftyp_box + box
                if self.record_mp4_path:
                    try:
                        os.makedirs(os.path.dirname(os.path.abspath(self.record_mp4_path)), exist_ok=True)
                        self._record_fp = open(self.record_mp4_path, "wb")
                        self._record_fp.write(self.init_segment)
                        self._record_fp.flush()
                        self._record_bytes += len(self.init_segment)
                        log(f"[http] Recording full fMP4 stream to {self.record_mp4_path}")
                    except Exception as exc:
                        log(f"[http] Failed to open record file {self.record_mp4_path}: {exc}", level="WARN", tag="HTTP")
                        self._record_fp = None
                self.init_ready.set()
                log(f"[http] fMP4 init segment ready ({len(self.init_segment)} B, codecs={self.codecs})")
            elif btype == b"moof":
                pending_moof = box
            elif btype == b"mdat" and pending_moof is not None:
                frag = pending_moof + box
                pending_moof = None
                with self._lock:
                    self.latest_fragment = frag
                    self.fragments_emitted += 1
                    viewers = list(self._viewers)
                if self._record_fp is not None:
                    try:
                        self._record_fp.write(frag)
                        self._record_bytes += len(frag)
                    except Exception as exc:
                        log(f"[http] Record write failed: {exc}", level="WARN", tag="HTTP")
                        try:
                            self._record_fp.close()
                        except Exception:
                            pass
                        self._record_fp = None
                for v in viewers:
                    v.push(frag)
        if not self._stop_event.is_set():
            rc = self._ff_proc.poll() if self._ff_proc else None
            log(
                f"FFmpeg stdout reader ended unexpectedly (returncode={rc}, frags={self.fragments_emitted})",
                level="ERROR",
                tag="FFMPEG",
                event="ffmpeg_reader_eof",
                data={"returncode": rc, "fragments_emitted": self.fragments_emitted},
            )

    def stop(self):
        if self._stop_event.is_set():
            return
        self._stop_event.set()
        if self._record_fp is not None:
            try:
                self._record_fp.flush()
                self._record_fp.close()
                log(f"[http] Closed fMP4 recording ({self._record_bytes} B): {self.record_mp4_path}")
            except Exception:
                pass
            self._record_fp = None
        for q in (self._video_write_q, self._audio_write_q):
            try:
                q.put(None, timeout=2.0)
            except queue.Full:
                try:
                    q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
        if self._video_writer_thread is not None:
            self._video_writer_thread.join(timeout=5.0)
        if self._audio_writer_thread is not None:
            self._audio_writer_thread.join(timeout=5.0)
        if self._ff_proc is not None and self._ff_proc.stdin is not None:
            try:
                self._ff_proc.stdin.close()
            except OSError:
                pass
        if self._audio_conn is not None:
            try:
                self._audio_conn.close()
            except OSError:
                pass
        if self._audio_srv is not None:
            try:
                self._audio_srv.close()
            except OSError:
                pass
        if self._reader_thread is not None:
            self._reader_thread.join(timeout=5.0)
        if self._ff_proc is not None:
            try:
                self._ff_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self._ff_proc.terminate()
                try:
                    self._ff_proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    self._ff_proc.kill()
        with self._lock:
            viewers = list(self._viewers)
        for v in viewers:
            v.close()
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except OSError:
                pass

# ---------------------------------------------------------------------------
# CLI & Live Streaming Loop
# ---------------------------------------------------------------------------


class RealTimeHttpPacer(threading.Thread):
    """Strict wall-clock 1.0x real-time fMP4 pacer ("online-game" lower-FPS mode).

    - Never drops live audio: every 400 ms PCM chunk from TCP plays intact.
    - Never starves Chrome: emits one 400 ms (10-frame) fMP4 block every 400.0 ms
      on a drift-free monotonic clock.
    - Idle mode: replays a pre-rendered seamless ping-pong idle loop at 25 fps
      with 0% GPU burn.
    - Speech mode: uniformly spaces the GPU's freshly rendered frames (~17 fps)
      across each 400 ms block so motion is smooth with zero periodic buffering spins
      and zero lip-sync drift.
    """

    def __init__(
        self,
        http_streamer,
        idle_frames,
        frame_bytes,
        block_frames,
        block_pcm_bytes,
        fps=25,
        sync_delay_blocks=2,
        max_audio_blocks=150,
    ):
        super().__init__(daemon=True, name="RealTimeHttpPacer")
        if not idle_frames:
            raise ValueError("idle_frames must be non-empty")
        self.http_streamer = http_streamer
        if len(idle_frames) >= 3:
            self._idle_loop = list(idle_frames) + list(idle_frames[-2:0:-1])
        else:
            self._idle_loop = list(idle_frames)
        self._idle_idx = 0
        self.frame_bytes = frame_bytes
        self.block_frames = block_frames
        self.block_pcm_bytes = block_pcm_bytes
        self.fps = fps
        self.block_s = block_frames / float(fps)
        self.sync_delay_blocks = max(0, int(sync_delay_blocks))
        self.max_audio_blocks = max(10, int(max_audio_blocks))
        self._zero_pcm = b"\x00" * block_pcm_bytes

        self._lock = threading.Lock()
        self._audio_q = collections.deque()
        self._speech_frames = collections.deque()
        self._last_frame = self._idle_loop[0]
        self._in_speech = False
        self._stop_ev = threading.Event()
        self._ema_fps = 13.0
        self._last_push_t = None
        self._frame_budget = 0.0
        self._consecutive_silent_blocks = 0

        self.blocks_emitted = 0
        self.idle_blocks_emitted = 0
        self.speech_blocks_emitted = 0
        self.audio_chunks_received = 0
        self.audio_chunks_dropped = 0
        self.speech_frames_pushed = 0
        self.unique_speech_frames_shown = 0
        self.hold_only_speech_blocks = 0
        self.max_tick_late_ms = 0.0

    def push_live_audio(self, pcm_bytes, is_silent):
        if len(pcm_bytes) != self.block_pcm_bytes:
            if len(pcm_bytes) < self.block_pcm_bytes:
                pcm_bytes = pcm_bytes + (b"\x00" * (self.block_pcm_bytes - len(pcm_bytes)))
            else:
                pcm_bytes = pcm_bytes[: self.block_pcm_bytes]
        with self._lock:
            self.audio_chunks_received += 1
            if len(self._audio_q) >= self.max_audio_blocks:
                self._audio_q.popleft()
                self.audio_chunks_dropped += 1
                log(
                    f"Pacer audio queue full ({self.max_audio_blocks}): dropped oldest chunk (total={self.audio_chunks_dropped})",
                    level="WARN",
                    tag="PACER",
                    event="pacer_audio_drop",
                    data={"audio_chunks_dropped": self.audio_chunks_dropped},
                )
            self._audio_q.append((pcm_bytes, bool(is_silent)))

    def push_speech_frames(self, raw_bytes, n_frames):
        if n_frames <= 0:
            return
        fb = self.frame_bytes
        frames = [bytes(raw_bytes[i * fb : (i + 1) * fb]) for i in range(n_frames)]
        now = time.monotonic()
        with self._lock:
            if self._last_push_t is not None:
                dt = now - self._last_push_t
                if 0.08 <= dt <= 2.5:
                    inst_fps = max(6.0, min(float(self.fps), n_frames / dt))
                    self._ema_fps = 0.85 * self._ema_fps + 0.15 * inst_fps
            self._last_push_t = now
            self.speech_frames_pushed += n_frames
            self._speech_frames.extend(frames)
            max_f = self.block_frames * 4
            while len(self._speech_frames) > max_f:
                self._speech_frames.popleft()

    def stop(self):
        self._stop_ev.set()

    def stats(self):
        with self._lock:
            speech_s = self.speech_blocks_emitted * self.block_s
            eff_fps = (self.unique_speech_frames_shown / speech_s) if speech_s > 0 else 0.0
            return {
                "mode": "realtime_pacer",
                "blocks_emitted": self.blocks_emitted,
                "idle_blocks_emitted": self.idle_blocks_emitted,
                "speech_blocks_emitted": self.speech_blocks_emitted,
                "audio_chunks_received": self.audio_chunks_received,
                "audio_chunks_dropped": self.audio_chunks_dropped,
                "audio_queue_depth": len(self._audio_q),
                "speech_frames_pushed": self.speech_frames_pushed,
                "unique_speech_frames_shown": self.unique_speech_frames_shown,
                "effective_speech_fps": round(eff_fps, 2),
                "hold_only_speech_blocks": self.hold_only_speech_blocks,
                "max_tick_late_ms": round(self.max_tick_late_ms, 1),
                "sync_delay_blocks": self.sync_delay_blocks,
                "in_speech": self._in_speech,
            }

    def _next_idle_block(self):
        out = bytearray(self.block_frames * self.frame_bytes)
        fb = self.frame_bytes
        n_loop = len(self._idle_loop)
        for i in range(self.block_frames):
            fr = self._idle_loop[self._idle_idx]
            out[i * fb : (i + 1) * fb] = fr
            self._last_frame = fr
            self._idle_idx = (self._idle_idx + 1) % n_loop
        return bytes(out)

    def _next_speech_block(self, avail):
        bf = self.block_frames
        fb = self.frame_bytes
        out = bytearray(bf * fb)
        n = len(avail)
        if n == 0:
            self.hold_only_speech_blocks += 1
            if self.hold_only_speech_blocks == 1 or (self.hold_only_speech_blocks % 10 == 0):
                log(
                    f"Pacer hold-only speech block (no new GPU frames ready; total={self.hold_only_speech_blocks})",
                    level="WARN",
                    tag="PACER",
                    event="pacer_hold_only",
                    data={"hold_only_speech_blocks": self.hold_only_speech_blocks},
                )
            for i in range(bf):
                out[i * fb : (i + 1) * fb] = self._last_frame
            return bytes(out)
        for i in range(bf):
            idx = (i * n) // bf
            fr = avail[idx]
            out[i * fb : (i + 1) * fb] = fr
        self._last_frame = avail[-1]
        self.unique_speech_frames_shown += n
        return bytes(out)

    def run(self):
        next_tick = time.monotonic()
        while not self._stop_ev.is_set():
            now = time.monotonic()
            delay = next_tick - now
            if delay > 0:
                if self._stop_ev.wait(timeout=delay):
                    break
            else:
                late_ms = -delay * 1000.0
                if late_ms > self.max_tick_late_ms:
                    self.max_tick_late_ms = late_ms
                if late_ms > 50.0:
                    log(
                        f"Pacer tick late by {late_ms:.1f} ms (max={self.max_tick_late_ms:.1f} ms)",
                        level="WARN",
                        tag="PACER",
                        event="pacer_tick_late",
                        data={"late_ms": round(late_ms, 1), "max_tick_late_ms": round(self.max_tick_late_ms, 1)},
                    )
                if -delay > 2.0:
                    next_tick = time.monotonic()
            next_tick += self.block_s

            with self._lock:
                if not self._in_speech:
                    while self._audio_q and self._audio_q[0][1]:
                        self._audio_q.popleft()
                    if len(self._audio_q) >= max(1, self.sync_delay_blocks):
                        self._in_speech = True
                        self._consecutive_silent_blocks = 0
                        self._frame_budget = 0.0
                        log(
                            f"Pacer state IDLE -> SPEECH (audio_q={len(self._audio_q)}, speech_frames_q={len(self._speech_frames)}, ema_fps={self._ema_fps:.1f})",
                            level="INFO",
                            tag="PACER",
                            event="pacer_speech_start",
                            data={"audio_q": len(self._audio_q), "speech_frames_q": len(self._speech_frames), "ema_fps": round(self._ema_fps, 2)},
                        )

                if self._in_speech:
                    if self._audio_q:
                        pcm_blk, is_sil = self._audio_q.popleft()
                    else:
                        pcm_blk = self._zero_pcm
                        is_sil = True
                    if is_sil and len(self._speech_frames) == 0:
                        self._consecutive_silent_blocks += 1
                    else:
                        self._consecutive_silent_blocks = 0
                    if (not self._audio_q and len(self._speech_frames) == 0) or self._consecutive_silent_blocks >= 2:
                        self._in_speech = False
                        self._consecutive_silent_blocks = 0
                        self._frame_budget = 0.0
                        log(
                            f"Pacer state SPEECH -> IDLE (speech_blocks={self.speech_blocks_emitted}, hold_only={self.hold_only_speech_blocks}, ema_fps={self._ema_fps:.1f})",
                            level="INFO",
                            tag="PACER",
                            event="pacer_speech_end",
                            data={"speech_blocks": self.speech_blocks_emitted, "hold_only": self.hold_only_speech_blocks, "ema_fps": round(self._ema_fps, 2)},
                        )
                else:
                    pcm_blk = self._zero_pcm
                    is_sil = True

                avail = []
                qlen = len(self._speech_frames)
                if qlen > 0:
                    rate_per_tick = self._ema_fps * self.block_s
                    if qlen <= 5:
                        rate_per_tick = max(2.0, rate_per_tick * 0.78)
                    elif qlen >= 16:
                        rate_per_tick = min(float(self.block_frames), rate_per_tick * 1.25)
                    self._frame_budget += rate_per_tick
                    target_take = min(qlen, self.block_frames, int(self._frame_budget))
                    if target_take == 0:
                        target_take = 1
                    self._frame_budget = max(0.0, self._frame_budget - target_take)
                    for _ in range(target_take):
                        avail.append(self._speech_frames.popleft())

                use_speech_video = self._in_speech or len(avail) > 0
                if use_speech_video:
                    rgb_blk = self._next_speech_block(avail)
                    self.speech_blocks_emitted += 1
                else:
                    rgb_blk = self._next_idle_block()
                    self.idle_blocks_emitted += 1
                self.blocks_emitted += 1

            self.http_streamer.push_block(rgb_blk, pcm_blk)


def parse_args():
    p = argparse.ArgumentParser(
        description=(
            "NVIDIA talking-head server. First run builds and downloads unless a matching "
            "warm --home is reused. Default launch listens on TCP 1234 and HTTP 8080."
        ),
        epilog=(
            "Living launch: python -B avatar/avatar_live_stream.py\n"
            "Setup only: python -B avatar/avatar_live_stream.py --setup-only\n"
            "Portrait: --ref, or wojciech_portrait.png in the Jarvis folder beside the repo.\n"
            "Laptop sends 16 kHz mono s16le PCM to TCP 1234 and POST /caption on HTTP 8080."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--ref",
        default=None,
        help="512x512 portrait. Default: wojciech_portrait.png in the Jarvis folder beside the repository",
    )
    src = p.add_mutually_exclusive_group()
    src.add_argument("--stream-wav", default=None, help="Stream an audio file chunk-by-chunk (16kHz s16le)")
    src.add_argument("--stdin-pcm", action="store_true", help="Read raw 16kHz mono s16le PCM from stdin until EOF")
    src.add_argument("--listen-tcp", default=None, metavar="HOST:PORT|PORT", help="Listen on TCP for raw 16kHz mono s16le PCM (e.g. 1234 or 127.0.0.1:1234)")

    p.add_argument("--out", default=None, help="Output MP4 path (512x512 H.264 BT.709 + muxed audio)")
    p.add_argument("--stdout-rgb", action="store_true", help="Write raw 512x512 uint8 RGB frames to stdout")
    p.add_argument("--home", default=default_home_dir(), help="Install/build directory (default: <script>/.avatar_live_stream_home)")
    p.add_argument("--setup-only", action="store_true", help="Run first-time build & download only and exit")

    # Streaming & calmer 4/5 defaults
    p.add_argument("--chunk-ms", type=int, default=400, help="Incoming audio read chunk size in ms (default: 400)")
    p.add_argument("--phrase-ms", type=int, default=400, help="Audio accumulation before push_phrase in ms (default: 400 = 1 block)")
    p.add_argument("--realtime", action="store_true", help="Pace --stream-wav at 1x real-time wall clock")
    p.add_argument("--loop", action="store_true", help="Repeat --stream-wav continuously until the process is stopped")
    p.add_argument("--cfg-scale", type=float, default=1.0, help="Audio CFG scale (default: 1.0)")
    p.add_argument("--seed", type=int, default=108, help="Motion noise seed (default: 108)")
    p.add_argument("--nfe", type=int, default=3, help="Sampler NFE steps (default: 3)")
    p.add_argument("--backend", default="cuda", help="Backend: cuda, cpu, vulkan (default: cuda)")
    p.add_argument("--no-overlap", dest="overlap", action="store_false", default=True, help="Disable overlapped GPU decode thread")
    p.add_argument("--no-pink-floor", dest="pink_floor", action="store_false", default=True, help="Disable -50 dBFS pink-noise mix on speech chunks")
    p.add_argument("--reanchor-every", type=int, default=None, help="Blocks before idle reanchor (default: 0 for file/stdin, 38 for --listen-tcp with max defer 75)")
    p.add_argument("--crf", type=int, default=14, help="x264 CRF for --out MP4 (default: 14)")

    # Raw TCP receiver tuning (--listen-tcp)
    p.add_argument("--tcp-timeout", type=float, default=5.0, help="TCP socket read timeout in seconds to detect dead sender (default: 5.0)")
    p.add_argument("--tcp-max-queue-s", type=float, default=60.0, help="Bounded TCP audio receive queue cap in seconds (default: 60.0 for zero dropped words in lockstep mode)")
    p.add_argument("--realtime-pacer", action="store_true", help="Enable experimental wall-clock real-time pacer (default: off, clean 1:1 lockstep)")
    p.add_argument("--dec-skip-levels", type=int, default=0, help="Skip top N decoder resolution levels (0=512x512, 1=256x256->512, 2=128x128->512)")
    p.add_argument("--dec-stride", type=int, default=1, help="Decode every Nth frame and blend in-between frames (1=all frames; default: 1)")
    p.add_argument("--max-connections", type=int, default=0, help="Exit cleanly after N TCP client connections (0=unlimited)")
    p.add_argument("--max-seconds", type=float, default=0.0, help="Stop cleanly after emitting S seconds of video in --listen-tcp mode (0=unlimited)")
    p.add_argument("--silence-dbfs", type=float, default=-48.0, help="RMS dBFS threshold below which a TCP chunk is treated as silence (default: -48.0)")

    # Built-in synced fMP4 HTTP live viewer
    p.add_argument("--http-port", type=int, default=8080, help="Built-in synced fMP4 HTTP live viewer port (default: 8080; 0 disables)")
    p.add_argument("--http-host", default="0.0.0.0", help="Bind address for built-in HTTP live viewer (default: 0.0.0.0)")
    p.add_argument("--http-encoder", choices=["nvenc", "x264"], default="x264", help="Video encoder for HTTP fMP4 stream (default: x264)")
    p.add_argument("--record-mp4", default=None, help="Save the full live fMP4 stream directly to a file (pass 'auto' to save next to the run log in logs/)")
    p.add_argument("--record-raw-mp4", default=None, help="Save raw model-output RGB video-only MP4 straight from emit_ready_frames() before HTTP muxing (pass 'auto' for logs/)")
    p.add_argument("--test-visualizer", action="store_true", help="Isolation test: stream a smooth 25fps FFmpeg music visualizer over HTTP (0%% GPU, bypasses avatar model)")

    # Permanent logging
    p.add_argument("--log-dir", default=default_log_dir(), help="Permanent log directory (default: <script>/logs)")
    p.add_argument("--log-level", choices=["DEBUG", "INFO", "WARN", "ERROR"], default="INFO", help="Minimum log level (default: INFO)")
    p.add_argument("--heartbeat-s", type=float, default=5.0, help="Seconds between permanent health heartbeats (default: 5.0)")
    return p.parse_args()


def ffprobe_info(path):
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size",
            "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json", path,
        ],
        text=True,
        **_NO_WINDOW,
    )
    d = json.loads(out)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), {})
    return dict(
        duration_s=round(float(d["format"]["duration"]), 2),
        size_mb=round(int(d["format"]["size"]) / 1e6, 2),
        resolution=f"{v.get('width')}x{v.get('height')}",
        fps=v.get("r_frame_rate"),
        vcodec=v.get("codec_name"),
        acodec=a.get("codec_name"),
    )


def run_test_visualizer(args):
    """Stream a smooth 25fps Windows Media Player-style FFmpeg music visualizer
    through the exact same HttpLiveStreamer fMP4 pipeline (0% GPU, bypasses model)."""
    if args.http_port <= 0:
        sys.exit("ERROR: --test-visualizer requires --http-port <PORT> (e.g. 8080).")
    width, height, fps, sr = 512, 512, 25, 16000
    block_frames = 10
    block_s = block_frames / float(fps)  # 0.400s
    frame_bytes = width * height * 3
    block_rgb_bytes = block_frames * frame_bytes
    block_pcm_bytes = int(sr * block_s) * 2  # 12800 B
    loop_s = 8
    n_blocks = int(loop_s / block_s)  # 20 exact blocks = 200 frames

    log(f"Generating {loop_s}s seamless 25fps FFmpeg music visualizer (0% GPU)...", tag="VISUALIZER", event="vis_gen_start")
    t0 = time.perf_counter()
    aexpr = (
        "0.28*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*2*t))"
        "+0.22*sin(2*PI*330*t+sin(2*PI*1.5*t))"
        "+0.18*sin(2*PI*440*t)*(0.5+0.5*cos(2*PI*4*t))"
        "+0.12*sin(2*PI*110*t)"
        "|"
        "0.28*sin(2*PI*220*t+1.57)*(0.5+0.5*cos(2*PI*2*t))"
        "+0.22*sin(2*PI*330*t+0.8+cos(2*PI*1.5*t))"
        "+0.18*sin(2*PI*554.37*t)*(0.5+0.5*sin(2*PI*4*t))"
        "+0.12*sin(2*PI*110*t+1.1)"
    )
    fc = (
        "[0:a]asplit=3[a1][a2][aout];"
        "[a1]avectorscope=s=512x512:r=25:mode=polar:draw=line:scale=sqrt:"
        "rc=40:gc=180:bc=255:rf=12:gf=30:bf=55[v1];"
        "[a2]showwaves=s=512x140:r=25:mode=cline:colors=0x00ffcc@0.9[v2];"
        "[v1][v2]overlay=0:372[v12];"
        "color=c=0xffcc00:s=28x16:r=25[bar];"
        "[v12][bar]overlay=x='mod(t*256,512)':y=8:shortest=1,format=rgb24[vout]"
    )
    import tempfile
    with tempfile.TemporaryDirectory(prefix="af_vis_") as td:
        v_raw_path = os.path.join(td, "vis_v.raw")
        a_raw_path = os.path.join(td, "vis_a.raw")
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"aevalsrc={aexpr}:s={sr}:d={loop_s}",
            "-filter_complex", fc,
            "-map", "[vout]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-r", str(fps), "-y", v_raw_path,
            "-map", "[aout]", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-y", a_raw_path,
        ]
        subprocess.run(cmd, check=True, **_NO_WINDOW)
        v_data = open(v_raw_path, "rb").read()
        a_data = open(a_raw_path, "rb").read()

    rgb_blocks = []
    pcm_blocks = []
    for i in range(n_blocks):
        v0 = i * block_rgb_bytes
        a0 = i * block_pcm_bytes
        if v0 + block_rgb_bytes <= len(v_data) and a0 + block_pcm_bytes <= len(a_data):
            rgb_blocks.append(v_data[v0 : v0 + block_rgb_bytes])
            pcm_blocks.append(a_data[a0 : a0 + block_pcm_bytes])
    del v_data, a_data
    gen_ms = (time.perf_counter() - t0) * 1000.0
    log(
        f"Visualizer ready: {len(rgb_blocks)} blocks ({len(rgb_blocks)*block_frames} unique frames) in {gen_ms:.0f} ms",
        tag="VISUALIZER",
        event="vis_gen_ready",
        data={"blocks": len(rgb_blocks), "gen_ms": round(gen_ms, 1)},
    )

    http_streamer = Fmp4HttpStreamer(
        host=args.http_host,
        port=args.http_port,
        width=width,
        height=height,
        fps=fps,
        sample_rate=sr,
        block_frames=block_frames,
        encoder=args.http_encoder,
        is_audio_connected_fn=lambda: True,
    )
    http_streamer.start()
    http_streamer.set_caption(
        "ISOLATION TEST: Smooth 25 fps Music Visualizer (0% GPU — HTTP fMP4 stream check)",
        delay_ms=0,
    )
    t_start = time.monotonic()
    next_tick = t_start
    idx = 0
    emitted = 0
    max_late_ms = 0.0
    last_hb = t_start
    try:
        while True:
            now = time.monotonic()
            if args.max_seconds > 0 and (now - t_start) >= args.max_seconds:
                break
            delay = next_tick - now
            if delay > 0:
                time.sleep(delay)
            else:
                late_ms = -delay * 1000.0
                if late_ms > max_late_ms:
                    max_late_ms = late_ms
            next_tick += block_s
            http_streamer.push_block(rgb_blocks[idx], pcm_blocks[idx])
            idx = (idx + 1) % len(rgb_blocks)
            emitted += 1
            if (time.monotonic() - last_hb) >= args.heartbeat_s:
                last_hb = time.monotonic()
                hs = http_streamer.health()
                log(
                    f"[HEARTBEAT] mode=VISUALIZER viewers={hs['viewers']} frags={hs['fragments_emitted']} blocks={emitted} max_late={max_late_ms:.1f}ms drops={http_streamer.blocks_dropped}",
                    tag="HEARTBEAT",
                    event="vis_heartbeat",
                    data={
                        "viewers": hs["viewers"],
                        "http_frags": hs["fragments_emitted"],
                        "blocks_emitted": emitted,
                        "max_late_ms": round(max_late_ms, 1),
                        "http_blocks_dropped": http_streamer.blocks_dropped,
                    },
                )
    except KeyboardInterrupt:
        log("Visualizer stopped by signal.", tag="SHUTDOWN", event="vis_stopped")
    finally:
        http_streamer.stop()


def main():
    args = parse_args()
    LOGGER.init(log_dir=args.log_dir, level=args.log_level)
    install_crash_hooks()
    audit_startup_environment(args)

    def _sig_handler(signum, _frame):
        try:
            sname = signal.Signals(signum).name
        except Exception:
            sname = str(signum)
        log(f"Received signal {sname} ({signum}); initiating clean shutdown.", level="WARN", tag="SHUTDOWN", event="signal_received", data={"signal": sname})
        raise KeyboardInterrupt(f"Signal {sname}")

    for _sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        _sig = getattr(signal, _sig_name, None)
        if _sig is not None:
            try:
                signal.signal(_sig, _sig_handler)
            except Exception:
                pass

    if args.test_visualizer:
        run_test_visualizer(args)
        return

    home = os.path.abspath(args.home)

    # First-run IF / ELSE bootstrap
    if not is_home_ready(home):
        bootstrap_home(home)
    else:
        log(f"[ready] Using existing live environment: {home}")

    if args.setup_only:
        log("Setup verified. Exiting (--setup-only).")
        return

    args.ref = resolve_ref(args.ref)
    if not (args.stream_wav or args.stdin_pcm or args.listen_tcp):
        args.listen_tcp = "1234"
    if not (args.out or args.stdout_rgb or args.http_port > 0):
        sys.exit("ERROR: Provide --out <file.mp4>, --stdout-rgb, and/or --http-port <PORT>.")

    p = home_paths(home)
    mon = VramMonitor(interval=2.0)
    mon.start()
    heartbeat = None

    # 1. Cold-start load model ONCE onto GPU (stays warm!)
    os.environ["AVATARFORCING_DEC_SKIP_LEVELS"] = str(args.dec_skip_levels)
    os.environ["AVATARFORCING_DEC_STRIDE"] = str(args.dec_stride)
    lib = AvatarForcingLib(p["dll"])
    t_load0 = time.perf_counter()
    ctx = lib.load(p["gguf"], {"backend": args.backend, "overlap": bool(args.overlap)})
    cold_load_ms = (time.perf_counter() - t_load0) * 1000.0
    info = lib.info(ctx)
    width = int(info.get("width", 512))
    height = int(info.get("height", 512))
    fps = int(info.get("fps", 25))
    sample_rate = int(info.get("sample_rate", 16000))
    block_frames = int(info.get("block_frames", 10))
    frame_bytes = width * height * 3
    log(
        f"[live] Model loaded in {cold_load_ms:.0f} ms "
        f"(device={info.get('device')}, {width}x{height}@{fps}fps, block={block_frames})"
    )

    # 2. Open live session ONCE (runs hidden 50-frame idle primer -> warm!)
    if args.reanchor_every is None:
        reanchor_every = 38 if args.listen_tcp else 0
        reanchor_max_defer = 75 if args.listen_tcp else 0
    else:
        reanchor_every = int(args.reanchor_every)
        reanchor_max_defer = (reanchor_every + 50) if reanchor_every > 0 else 0

    session_opts = {
        "live": True,
        "cfg_scale": float(args.cfg_scale),
        "seed": int(args.seed),
        "nfe": int(args.nfe),
        "audio_mode": "raw",
        "live_queue_blocks": 6,
        "live_max_ahead_seconds": 30,
        "live_reanchor_every": reanchor_every,
        "live_reanchor_max_defer": reanchor_max_defer,
    }
    if args.listen_tcp or reanchor_every > 0:
        session_opts["live_reanchor_fade"] = "pixel"
        session_opts["live_reanchor_fade_frames"] = 10
    t_open0 = time.perf_counter()
    sess = lib.open_session(ctx, os.path.abspath(args.ref), session_opts)
    warm_primer_ms = (time.perf_counter() - t_open0) * 1000.0
    log(f"[live] Warm primer ready in {warm_primer_ms:.0f} ms (cfg={args.cfg_scale}, seed={args.seed}, nfe={args.nfe})")

    # 3. Prepare output sinks (--out video pipe + temp clean WAV, and/or --stdout-rgb)
    tmp_dir = tempfile.mkdtemp(prefix="avatar_live_")
    tmp_vid = os.path.join(tmp_dir, "video_only.mp4")
    tmp_wav = os.path.join(tmp_dir, "audio_clean.wav")
    ff_proc = None
    wav_writer = None
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        ff_proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
                "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", tmp_vid,
            ],
            stdin=subprocess.PIPE,
            **_NO_WINDOW,
        )
        wav_writer = wave.open(tmp_wav, "wb")
        wav_writer.setnchannels(1)
        wav_writer.setsampwidth(2)
        wav_writer.setframerate(sample_rate)

    http_streamer = None
    pacer = None
    idle_rgb_blocks = []
    idle_block_idx = 0
    idle_zero_pcm = b''
    http_rgb_accum = bytearray()
    http_pcm_accum = bytearray()
    block_rgb_bytes = block_frames * frame_bytes
    block_pcm_bytes = max(160, int(round(sample_rate * block_frames / float(fps)))) * 2
    record_mp4_path = None
    if args.record_mp4:
        if args.record_mp4.strip().lower() == "auto":
            rec_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
            rec_ts = time.strftime("%Y%m%d_%H%M%S")
            record_mp4_path = os.path.join(rec_dir, f"avatar_live_{rec_ts}_pid{os.getpid()}.mp4")
        else:
            record_mp4_path = args.record_mp4
    raw_ff_proc = None
    raw_mp4_path = None
    if args.record_raw_mp4:
        if args.record_raw_mp4.strip().lower() == "auto":
            rec_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
            os.makedirs(rec_dir, exist_ok=True)
            rec_ts = time.strftime("%Y%m%d_%H%M%S")
            raw_mp4_path = os.path.join(rec_dir, f"avatar_live_{rec_ts}_pid{os.getpid()}_raw_model.mp4")
        else:
            raw_mp4_path = args.record_raw_mp4
            os.makedirs(os.path.dirname(os.path.abspath(raw_mp4_path)), exist_ok=True)
        raw_ff_proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
                "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-crf", "18", "-pix_fmt", "yuv420p",
                "-g", str(block_frames), "-keyint_min", str(block_frames), "-bf", "0",
                "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof",
                raw_mp4_path,
            ],
            stdin=subprocess.PIPE,
            **_NO_WINDOW,
        )
        log(f"[probe] Recording raw model-output video (no audio, pre-HTTP) to {raw_mp4_path}", tag="PROBE", event="raw_probe_start", data={"path": raw_mp4_path, "pid": raw_ff_proc.pid})
    if args.http_port > 0:
        http_streamer = Fmp4HttpStreamer(
            host=args.http_host,
            port=args.http_port,
            width=width,
            height=height,
            fps=fps,
            sample_rate=sample_rate,
            block_frames=block_frames,
            encoder=args.http_encoder,
            record_mp4_path=record_mp4_path,
        )
        http_streamer.start()

    pull_cap = block_frames * 2
    pull_buf = (ctypes.c_uint8 * (pull_cap * frame_bytes))()
    pink = PinkNoiseFloor(seed=args.seed) if args.pink_floor else None

    total_frames = 0
    total_blocks = 0
    step_times_ms = []
    av_pcm_underflows = [0]
    first_push_t = None
    first_frame_latency_ms = None
    phrase_bytes_target = max(160, int(sample_rate * args.phrase_ms / 1000.0)) * 2
    pcm_accum = bytearray()

    def emit_ready_frames():
        nonlocal total_frames, first_frame_latency_ms, raw_ff_proc
        pulled_total = 0
        while True:
            ready = lib.frames_ready(sess)
            if ready <= 0:
                break
            n = lib.pull_frames(ctx, sess, pull_buf, min(ready, pull_cap))
            if n <= 0:
                break
            if first_frame_latency_ms is None and first_push_t is not None:
                first_frame_latency_ms = (time.perf_counter() - first_push_t) * 1000.0
            raw = memoryview(pull_buf)[: n * frame_bytes]
            if ff_proc is not None:
                ff_proc.stdin.write(raw)
            if raw_ff_proc is not None and raw_ff_proc.stdin is not None:
                try:
                    raw_ff_proc.stdin.write(raw)
                    raw_ff_proc.stdin.flush()
                except Exception as exc:
                    log(f"[probe] raw_model MP4 write failed: {exc}", level="WARN", tag="PROBE")
                    raw_ff_proc = None
            if args.stdout_rgb:
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
            if pacer is not None:
                pacer.push_speech_frames(raw, n)
            elif http_streamer is not None:
                http_rgb_accum.extend(raw)
                while len(http_rgb_accum) >= block_rgb_bytes:
                    rgb_blk = bytes(http_rgb_accum[:block_rgb_bytes])
                    del http_rgb_accum[:block_rgb_bytes]
                    if len(http_pcm_accum) >= block_pcm_bytes:
                        pcm_blk = bytes(http_pcm_accum[:block_pcm_bytes])
                        del http_pcm_accum[:block_pcm_bytes]
                    else:
                        have_b = len(http_pcm_accum)
                        av_pcm_underflows[0] += 1
                        log(
                            f"A/V sync underflow: video block ready with only {have_b}/{block_pcm_bytes}B PCM (total_underflows={av_pcm_underflows[0]})",
                            level="WARN",
                            tag="SYNC",
                            event="av_pcm_underflow",
                            data={"have_bytes": have_b, "need_bytes": block_pcm_bytes, "total_frames": total_frames, "total_blocks": total_blocks, "underflows": av_pcm_underflows[0]},
                        )
                        pcm_blk = bytes(http_pcm_accum) + (b"\x00" * (block_pcm_bytes - have_b))
                        http_pcm_accum.clear()
                    http_streamer.push_block(rgb_blk, pcm_blk)
            total_frames += n
            pulled_total += n
        return pulled_total

    def step_one_block():
        nonlocal total_blocks
        while True:
            emit_ready_frames()
            t_s0 = time.perf_counter()
            rc = lib.step(ctx, sess)
            dt_ms = (time.perf_counter() - t_s0) * 1000.0
            if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                if emit_ready_frames() == 0:
                    time.sleep(0.005)
                continue
            total_blocks += 1
            step_times_ms.append(dt_ms)
            emit_ready_frames()
            return rc

    t_stream_start = time.perf_counter()
    total_audio_samples = 0
    tcp_stats = {}
    final_session_stats = {}
    receiver = None
    try:
        if args.listen_tcp:
            bind_host, bind_port = parse_host_port(args.listen_tcp)
            phrase_s = max(0.01, (phrase_bytes_target / 2.0) / float(sample_rate))
            max_chunks = max(1, int(round(args.tcp_max_queue_s / phrase_s)))
            zero_chunk_bytes = b"\x00" * phrase_bytes_target

            if http_streamer is not None:
                t_idle0 = time.perf_counter()
                idle_frames = []
                for _ in range(4):
                    lib.step(ctx, sess)
                    while True:
                        rdy = lib.frames_ready(sess)
                        if rdy <= 0:
                            break
                        got = lib.pull_frames(ctx, sess, pull_buf, min(rdy, pull_cap))
                        if got <= 0:
                            break
                        mv = memoryview(pull_buf)[: got * frame_bytes]
                        for fi in range(got):
                            idle_frames.append(bytes(mv[fi * frame_bytes : (fi + 1) * frame_bytes]))
                # ROOT-CAUSE FIX (A/V sync): with overlap=True, the async GPU decoder still holds
                # in-flight idle blocks after the 4 lib.step() calls. Drain ALL of them before
                # opening TCP port 1234 so leftover idle frames NEVER flush into Chunk 0's audio!
                idle_drain_deadline = time.perf_counter() + 15.0
                while time.perf_counter() < idle_drain_deadline:
                    while True:
                        rdy = lib.frames_ready(sess)
                        if rdy <= 0:
                            break
                        got = lib.pull_frames(ctx, sess, pull_buf, min(rdy, pull_cap))
                        if got <= 0:
                            break
                        mv = memoryview(pull_buf)[: got * frame_bytes]
                        for fi in range(got):
                            idle_frames.append(bytes(mv[fi * frame_bytes : (fi + 1) * frame_bytes]))
                    st_idle = lib.stats(sess)
                    if st_idle.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                        break
                    time.sleep(0.005)
                st_idle = lib.stats(sess)
                log(
                    f"[live] Warm idle loop cached ({len(idle_frames)} frames, queued_frames={st_idle.get('queued_frames', 0)} in "
                    f"{(time.perf_counter() - t_idle0)*1000.0:.0f} ms; 0% GPU burn while idle)"
                )
                idle_rgb_blocks = []
                if idle_frames:
                    for bi in range(0, len(idle_frames), block_frames):
                        chunk_f = idle_frames[bi : bi + block_frames]
                        if len(chunk_f) < block_frames:
                            chunk_f = chunk_f + [idle_frames[-1]] * (block_frames - len(chunk_f))
                        idle_rgb_blocks.append(b"".join(chunk_f))
                idle_block_idx = 0
                idle_zero_pcm = b"\x00" * block_pcm_bytes
                if args.realtime_pacer:
                    pacer = RealTimeHttpPacer(
                        http_streamer=http_streamer,
                        idle_frames=idle_frames,
                        frame_bytes=frame_bytes,
                        block_frames=block_frames,
                        block_pcm_bytes=block_pcm_bytes,
                        fps=fps,
                        sync_delay_blocks=2,
                    )
                    http_streamer.pacer_stats_fn = pacer.stats
                    pacer.start()
                elif idle_rgb_blocks:
                    # Push one initial idle block so /health init_ready becomes True immediately (0% GPU burn)
                    http_streamer.push_block(idle_rgb_blocks[0], idle_zero_pcm)
                    idle_block_idx = 1 % len(idle_rgb_blocks)
                    log("[live] Clean 1:1 lockstep mode active (zero frame repetition, zero artificial buffer, 0% GPU idle)")

            receiver = TcpPcmReceiver(
                host=bind_host,
                port=bind_port,
                phrase_bytes_target=phrase_bytes_target,
                tcp_timeout=args.tcp_timeout,
                max_chunks=max_chunks,
                silence_dbfs=args.silence_dbfs,
                max_connections=args.max_connections,
                on_chunk_cb=(pacer.push_live_audio if pacer is not None else None),
                skip_silent_queue=False,  # FIX: silent chunks must reach the model like --stream-wav
            )
            if http_streamer is not None:
                http_streamer.is_audio_connected_fn = lambda: receiver.is_connected
            receiver.start()
            receiver.ready_event.wait()
            if receiver.bind_error is not None:
                raise RuntimeError(f"TCP bind failed on {bind_host}:{bind_port}: {receiver.bind_error}")

            log(
                f"LISTENING tcp://{bind_host}:{bind_port}",
                level="INFO",
                tag="TCP",
                event="tcp_listening",
                data={"host": bind_host, "port": bind_port, "max_chunks": max_chunks, "silence_dbfs": args.silence_dbfs},
            )
            heartbeat = RuntimeHeartbeat(
                interval_s=args.heartbeat_s,
                vram_mon=mon,
                get_http=lambda: http_streamer,
                get_pacer=lambda: pacer,
                get_tcp=lambda: receiver,
            )
            heartbeat.start()
            connections_handled = 0
            speech_chunks = 0
            silence_skipped_chunks = 0
            silence_idle_blocks = 0
            reanchor_requests = 0

            try:
                while True:
                    if args.max_seconds > 0 and (total_frames / float(fps)) >= args.max_seconds:
                        log(f"[tcp] Reached --max-seconds ({args.max_seconds:.2f}s); stopping cleanly.")
                        break

                    ev = receiver.pop_event(timeout=0.05 if pacer is not None else phrase_s)
                    if ev is None:
                        if receiver.finished:
                            break
                        if pacer is None and not receiver.is_connected:
                            if http_streamer is not None and idle_rgb_blocks:
                                http_streamer.push_block(idle_rgb_blocks[idle_block_idx], idle_zero_pcm)
                                idle_block_idx = (idle_block_idx + 1) % len(idle_rgb_blocks)
                                silence_idle_blocks += 1
                            elif args.stdout_rgb:
                                step_one_block()
                                silence_idle_blocks += 1
                                if wav_writer is not None:
                                    wav_writer.writeframes(zero_chunk_bytes)
                                total_audio_samples += len(zero_chunk_bytes) // 2
                        continue

                    kind = ev[0]
                    if kind == "CHUNK":
                        # FIX (LAN pause-reset): every received chunk, silent or not, goes through the
                        # model exactly like --stream-wav (same pink noise floor on silent chunks, same
                        # http_pcm_accum audio). Previously a connected silent chunk was either dropped
                        # or replaced by the cached front-facing idle pose, which snapped the face back
                        # to the startup pose at every natural pause. idle_rgb_blocks is now used ONLY
                        # while no sender is connected (see the ev is None branch above).
                        _, piece, is_silent = ev
                        if is_silent:
                            # Counted only for the disconnect log; no longer skipped.
                            silence_skipped_chunks += 1
                        if pacer is None and http_streamer is not None:
                            http_pcm_accum.extend(piece)
                        if wav_writer is not None:
                            wav_writer.writeframes(piece)
                        total_audio_samples += len(piece) // 2
                        if first_push_t is None:
                            first_push_t = time.perf_counter()
                        st_before = lib.stats(sess)
                        prev_reanchors = st_before.get("reanchors", 0)
                        stepped_now = 0
                        if is_silent:
                            # Connected pause: step 1 block on LiveSchedule idle so pause reanchor
                            # fires smoothly between sentences (with 10-frame pixel crossfade).
                            step_one_block()
                            stepped_now = 1
                            st = lib.stats(sess)
                        else:
                            f32 = pcm16_bytes_to_f32(piece)
                            if pink is not None:
                                f32 = pink.apply_if_silent(f32)
                            lib.push_phrase(ctx, sess, f32, sample_rate=sample_rate, at_frame=-1)
                            speech_chunks += 1
                            st = lib.stats(sess)
                            while st.get("next_frame", 0) + block_frames <= st.get("speech_end", 0):
                                step_one_block()
                                stepped_now += 1
                                st = lib.stats(sess)
                        new_reanchors = st.get("reanchors", 0)
                        if new_reanchors > prev_reanchors:
                            log(
                                f"Reanchor #{new_reanchors} fired at block={total_blocks} frame={st.get('last_reanchor_frame')} silent_chunk={is_silent} ms={st.get('last_reanchor_ms')}",
                                level="INFO",
                                tag="REANCHOR",
                                event="model_reanchor",
                                data={
                                    "reanchors": new_reanchors,
                                    "block_idx": total_blocks,
                                    "last_reanchor_frame": st.get("last_reanchor_frame"),
                                    "silent_chunk": is_silent,
                                    "last_reanchor_ms": st.get("last_reanchor_ms"),
                                },
                            )
                        last_ms = step_times_ms[-1] if step_times_ms else 0.0
                        eff_fps_now = (block_frames * 1000.0 / last_ms) if last_ms > 0 else 0.0
                        log(
                            f"Block #{total_blocks} step={last_ms:.1f}ms ({eff_fps_now:.1f}fps) q_frames={st.get('queued_frames', 0)} pcm_buf={len(http_pcm_accum)}B",
                            level="WARN" if last_ms > 420.0 else "DEBUG",
                            tag="MODEL",
                            event="model_block_step",
                            data={
                                "block_idx": total_blocks,
                                "step_ms": round(last_ms, 1),
                                "eff_fps": round(eff_fps_now, 1),
                                "stepped_now": stepped_now,
                                "queued_frames": st.get("queued_frames", 0),
                                "ready_frames": st.get("ready_frames", 0),
                                "pcm_accum_bytes": len(http_pcm_accum),
                                "rgb_accum_bytes": len(http_rgb_accum),
                                "is_silent": is_silent,
                            },
                        )
                    elif kind == "DISCONNECT":
                        dinfo = ev[1]
                        # Finish stepping any remaining pushed speech frames from this connection
                        st = lib.stats(sess)
                        while st.get("next_frame", 0) < st.get("speech_end", 0):
                            step_one_block()
                            st = lib.stats(sess)
                        # ROOT-CAUSE FIX (A/V sync): drain overlapped decoder completely on disconnect
                        # so tail speech blocks pair with their exact PCM and never leak into the next call.
                        disc_drain_deadline = time.perf_counter() + 15.0
                        while time.perf_counter() < disc_drain_deadline:
                            emit_ready_frames()
                            st = lib.stats(sess)
                            if st.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                                break
                            time.sleep(0.005)
                        emit_ready_frames()
                        rem_pcm = len(http_pcm_accum)
                        rem_rgb = len(http_rgb_accum)
                        if rem_pcm or rem_rgb:
                            log(
                                f"Post-disconnect buffer residue cleared: pcm={rem_pcm}B rgb={rem_rgb}B",
                                level="WARN",
                                tag="SYNC",
                                event="disconnect_buffer_residue",
                                data={"rem_pcm_bytes": rem_pcm, "rem_rgb_bytes": rem_rgb},
                            )
                            http_pcm_accum.clear()
                            http_rgb_accum.clear()

                        avg_step = round(sum(step_times_ms) / len(step_times_ms), 1) if step_times_ms else None
                        max_step = round(max(step_times_ms), 1) if step_times_ms else None
                        connections_handled += 1
                        log(
                            f"Client #{dinfo['conn_id']} disconnected ({dinfo['reason']}): "
                            f"dur={dinfo.get('duration_s')}s, bytes={dinfo['bytes']} "
                            f"({dinfo.get('avg_Bps')} B/s, rt={dinfo.get('rt_ratio')}x), "
                            f"chunks={dinfo['chunks']} (speech={dinfo['speech_chunks']}, silent={dinfo['silent_chunks']}), "
                            f"tcp_dt=[{dinfo.get('dt_ms_min')}..{dinfo.get('dt_ms_max')}]ms, max_q={dinfo.get('max_queue_depth')}, "
                            f"step_ms(avg={avg_step},max={max_step}), av_underflows={av_pcm_underflows[0]}, "
                            f"tail_discarded={dinfo['tail_discarded_bytes']}B",
                            level="INFO",
                            tag="TCP",
                            event="tcp_client_disconnect",
                            data={
                                **dinfo,
                                "silence_skipped": silence_skipped_chunks,
                                "connected_silent_chunks": silence_skipped_chunks,
                                "idle_blocks": silence_idle_blocks,
                                "avg_step_ms": avg_step,
                                "max_step_ms": max_step,
                                "av_pcm_underflows": av_pcm_underflows[0],
                            },
                        )
                        # Keep model & session 100% warm; schedule clean reanchor for next connection
                        lib.reanchor(ctx, sess)
                        reanchor_requests += 1

                        if args.max_connections > 0 and connections_handled >= args.max_connections:
                            log(f"[tcp] Handled --max-connections ({args.max_connections}); stopping cleanly.")
                            break
            except KeyboardInterrupt:
                log("[tcp] Interrupted by user (Ctrl+C); shutting down cleanly.")

            receiver.stop()
            receiver.join(timeout=2.0)
            if pacer is not None:
                pacer.stop()
                pacer.join(timeout=2.0)

            tcp_stats = {
                "listen": f"{bind_host}:{bind_port}",
                "connections_handled": connections_handled,
                "model_loads": 1,
                "session_opens": 1,
                "total_rx_bytes": receiver.total_rx_bytes,
                "speech_chunks": speech_chunks,
                "silence_skipped_chunks": silence_skipped_chunks,
                "silence_idle_blocks": silence_idle_blocks,
                "dropped_chunks": receiver.dropped_chunks,
                "dropped_speech_chunks": receiver.dropped_speech_chunks,
                "pacer": (pacer.stats() if pacer is not None else None),
                "dropped_silent_chunks": receiver.dropped_silent_chunks,
                "reanchor_requests": reanchor_requests,
                "silence_dbfs": args.silence_dbfs,
                "tcp_timeout_s": args.tcp_timeout,
                "tcp_max_queue_chunks": max_chunks,
            }
        else:
            for raw_chunk in iter_pcm_chunks(args, sample_rate=sample_rate):
                if http_streamer is not None:
                    http_pcm_accum.extend(raw_chunk)
                if wav_writer is not None:
                    wav_writer.writeframes(raw_chunk)
                total_audio_samples += len(raw_chunk) // 2
                pcm_accum.extend(raw_chunk)

                while len(pcm_accum) >= phrase_bytes_target:
                    piece = bytes(pcm_accum[:phrase_bytes_target])
                    del pcm_accum[:phrase_bytes_target]
                    f32 = pcm16_bytes_to_f32(piece)
                    if pink is not None:
                        f32 = pink.apply_if_silent(f32)
                    if first_push_t is None:
                        first_push_t = time.perf_counter()
                    lib.push_phrase(ctx, sess, f32, sample_rate=sample_rate, at_frame=-1)

                    # Step blocks as audio covers them
                    st = lib.stats(sess)
                    while st.get("next_frame", 0) + block_frames <= st.get("speech_end", 0):
                        step_one_block()
                        st = lib.stats(sess)

            # Flush final partial audio chunk
            if len(pcm_accum) >= 2:
                f32 = pcm16_bytes_to_f32(bytes(pcm_accum))
                pcm_accum.clear()
                if pink is not None:
                    f32 = pink.apply_if_silent(f32)
                if first_push_t is None:
                    first_push_t = time.perf_counter()
                lib.push_phrase(ctx, sess, f32, sample_rate=sample_rate, at_frame=-1)

            # Step until all pushed speech frames are computed
            st = lib.stats(sess)
            while st.get("next_frame", 0) < st.get("speech_end", 0):
                step_one_block()
                st = lib.stats(sess)

        # Drain overlapped decoder queue cleanly
        drain_deadline = time.perf_counter() + 30.0
        while time.perf_counter() < drain_deadline:
            emit_ready_frames()
            st = lib.stats(sess)
            if st.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                break
            time.sleep(0.01)
        emit_ready_frames()
        final_session_stats = lib.stats(sess)
    finally:
        if heartbeat is not None:
            heartbeat.stop()
        if receiver is not None:
            receiver.stop()
        http_stats = http_streamer.stats() if http_streamer is not None else {}
        if pacer is not None:
            pacer.stop()
            pacer.join(timeout=2.0)
        if http_streamer is not None:
            http_streamer.stop()
        lib.lib.avatarforcing_session_close(sess)
        lib.lib.avatarforcing_free(ctx)
        if wav_writer is not None:
            wav_writer.close()
        if raw_ff_proc is not None:
            try:
                if raw_ff_proc.stdin is not None:
                    raw_ff_proc.stdin.close()
                raw_ff_proc.wait(timeout=5.0)
                log(f"[probe] Closed raw model-output video: {raw_mp4_path}", tag="PROBE", event="raw_probe_close", data={"path": raw_mp4_path})
            except Exception:
                try:
                    raw_ff_proc.terminate()
                except Exception:
                    pass
        if ff_proc is not None:
            ff_proc.stdin.close()
            rc = ff_proc.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg video pipe failed with code {rc}")

    stream_wall_s = time.perf_counter() - t_stream_start

    # 4. Mux clean streamed audio into final --out MP4 (stream-copy video, zero re-encode!)
    out_info = {}
    try:
        if args.out:
            mux_cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", tmp_vid, "-i", tmp_wav,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest", "-movflags", "+faststart", args.out,
            ]
            rc = subprocess.call(mux_cmd, stdout=sys.stderr, stderr=sys.stderr, **_NO_WINDOW)
            if rc != 0:
                raise RuntimeError(f"ffmpeg audio mux failed with code {rc}")
            out_info = ffprobe_info(args.out)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    mon.stop()
    avg_block_ms = (sum(step_times_ms) / len(step_times_ms)) if step_times_ms else 0.0
    steady_fps = (block_frames / (avg_block_ms / 1000.0)) if avg_block_ms > 0 else 0.0

    summary = {
        "engine": "avatar_live_stream",
        "home": home,
        "input_mode": "listen-tcp" if args.listen_tcp else ("stream-wav" if args.stream_wav else "stdin-pcm"),
        "cold_start_load_ms": round(cold_load_ms, 1),
        "warm_primer_ms": round(warm_primer_ms, 1),
        "first_frame_latency_ms": round(first_frame_latency_ms, 1) if first_frame_latency_ms is not None else None,
        "blocks": total_blocks,
        "total_frames": total_frames,
        "audio_seconds": round(total_audio_samples / float(sample_rate), 2),
        "stream_wall_s": round(stream_wall_s, 2),
        "avg_block_ms": round(avg_block_ms, 1),
        "steady_fps": round(steady_fps, 2),
        "effective_fps": round(total_frames / max(stream_wall_s, 0.01), 2),
        "peak_vram_mib": mon.peak_vram_mib if mon.peak_vram_mib is not None else (max(mon.samples) if mon.samples else None),
        "max_gpu_temp_c": mon.max_temp_c,
        "log_path": LOGGER.log_path,
        "jsonl_path": LOGGER.jsonl_path,
        "settings": {
            "cfg_scale": args.cfg_scale,
            "seed": args.seed,
            "nfe": args.nfe,
            "chunk_ms": args.chunk_ms,
            "phrase_ms": args.phrase_ms,
            "pink_floor": args.pink_floor,
            "overlap": args.overlap,
            "reanchor_every": reanchor_every,
            "reanchor_max_defer": reanchor_max_defer,
        },
        "reanchors": final_session_stats.get("reanchors", 0),
        **({"tcp": tcp_stats} if tcp_stats else {}),
        **({"http": http_stats} if http_stats else {}),
        "output": args.out,
        **out_info,
    }
    log("Clean shutdown complete.", level="INFO", tag="SHUTDOWN", event="final_summary", data=summary)
    LOGGER.close()


if __name__ == "__main__":
    main()
