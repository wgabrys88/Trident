# EB-W Pokka Q8 Direct TCP Audio Sender — Golden Working Snapshot (2026-12-27)

This archive preserves the exact working laptop (`EB-W`) audio-synthesis and LAN streaming setup that produced the signed-off 78-second live real-time talking-head clip (`avatar_live_20261227_151717_pid11944_speech_78s.mp4`) on `PE-DMLW` (`192.168.16.31`).

## Verified Hardware & OS (`EB-W`)
- **OS:** Windows (x64)
- **CPU / GPU:** Intel Core i5-1145G7 with Intel Iris Xe iGPU (`wgpu` / Vulkan)
- **Network:** Wi-Fi LAN `192.168.16.45/26` -> `PE-DMLW` `192.168.16.31/26` (wired 1 Gbps)
- **Audio devices opened by sender:** **Zero** (no microphone, no speakers, no WASAPI loopback, no VB-Cable).

## Exact Script Preserved
- File: `pokka_tcp_sender.py` (SHA256: `dfc063657357b4546bb2540ed179515706cd95789782db1aa289ae1b81e682a6`)
- Original location on `EB-W`: `C:\Users\eb-wjt\Downloads\trident-avatar-bridge\pokka_tcp_sender.py`
- Reference voice file (never committed to git): `C:\Users\eb-wjt\Downloads\Jarvis\reference.wav` (14.16 s, 48 kHz mono 16-bit PCM).

## From-Scratch Environment Setup (Windows PowerShell)
`pokka-tts==1.0.8` requires **Python >= 3.12**.

1. Install `uv` (if not already installed):
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
2. Create a Python 3.12 virtual environment and install exact packages:
   ```powershell
   New-Item -ItemType Directory -Force 'C:\Users\eb-wjt\Downloads\pokka-test' | Out-Null
   Set-Location 'C:\Users\eb-wjt\Downloads\pokka-test'
   uv venv --python 3.12 .venv
   uv pip install --python .\.venv\Scripts\python.exe pokka-tts==1.0.8 scipy==1.18.1 numpy==2.5.5
   ```
   (Full pinned lockfile is in `requirements-lock.txt` alongside this file.)
3. Place the reference voice WAV at:
   ```text
   C:\Users\eb-wjt\Downloads\Jarvis\reference.wav
   ```
4. Model weights (`bgub/pokka`, quantized `pokka-q8`, ~497 MB) auto-download on first run via `PokkaTTS.from_pretrained()` into:
   ```text
   %USERPROFILE%\.cache\huggingface\hub\models--bgub--pokka
   ```
   Default options are used (`backend=auto`, which selects `wgpu` on Intel Iris Xe, `SAMPLE_RATE=24000`).

## Exact Wire Protocol to `PE-DMLW`
- **Audio ingest:** Raw TCP to `192.168.16.31:1234` with `TCP_NODELAY=1`.
- **Audio format:** Raw headerless `16000 Hz`, mono (`1` ch), signed 16-bit little-endian (`s16le`) PCM.
- **Pacing:** `20 ms` frames (`320` samples = `640` bytes per `sendall`) using Windows 1 ms multimedia timer (`winmm.timeBeginPeriod(1)`) + busy-wait final 2 ms. Silent `640`-byte zero frames are sent continuously whenever the speech queue is empty so the receiver clock never stalls.
- **Resampling & loudness:** Pokka Q8 `24000 Hz` float32 -> `scipy.signal.resample_poly(wav_24k, 2, 3)` (`16000 Hz`) -> active-speech RMS normalization to `-20.0 dBFS` (over frames > `-45 dBFS`) with `-1.5 dBFS` peak ceiling -> `s16le`.
- **Live captions:** Background HTTP thread sends `POST http://192.168.16.31:8080/caption` with JSON `{"text": "..."}` whenever the active line changes (and `{"text": ""}` during silence / shutdown) without blocking the 20 ms TCP audio loop.
- **Clean shutdown:** `sock.shutdown(socket.SHUT_WR)` followed by `sock.close()`.

## CLI Flags (`pokka_tcp_sender.py`)
- `--host` (default `192.168.16.31`)
- `--port` (default `1234`)
- `--caption-url` (default `http://<host>:8080/caption`; `""` disables)
- `--duration` (default `0.0`, plays full presenter script)
- `--ref` (default `C:\Users\eb-wjt\Downloads\Jarvis\reference.wav`)
- `--no-norm` (disable `-20 dBFS` active-speech RMS normalization)
- `--log-dir` (default auto-creates `C:\Users\eb-wjt\Downloads\trident-avatar-bridge\logs\pokka_run_YYYYMMDD_HHMMSS\`)

## Exact Working One-Liner Launch Command (`EB-W`)
```powershell
& 'C:\Users\eb-wjt\Downloads\pokka-test\.venv\Scripts\python.exe' -B 'C:\Users\eb-wjt\Downloads\trident-avatar-bridge\pokka_tcp_sender.py'
```

## Verified Run Evidence (`2026-12-27 15:18:00 CET`)
- `EB-W` forensic bundle: `C:\Users\eb-wjt\Downloads\trident-avatar-bridge\logs\pokka_run_20261227_151800\` (`sender.log`, `sent_audio_16k.wav`, `chunks.csv`, `summary.json`)
- Results: `77.3 s`, `7/7` lines, `3,863` chunks (`3,262` active / `601` silent), `0` drops, `0` underruns (`0.78–17.54 s` queue headroom), `dt_p99=20.038 ms`, `dt_max=45.006 ms`, `send_max=14.726 ms`, `16/16` captions ok, `Exit code: 0`.
- Note: Watch the live browser viewer on the Galaxy S24 (`http://192.168.16.31:8080/`) rather than Chrome on `EB-W` so Chrome video decoding does not contend with Pokka's `wgpu` synthesis on `EB-W`'s shared Intel Iris Xe iGPU.
