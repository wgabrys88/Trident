# Live Talking-Head Avatar Server — Golden Snapshot (`2026-12-27`)

This folder preserves the exact NVIDIA PC (`PE-DMLW`) server script, CLI flags, environment setup, and LAN streaming contract that produced the verified winning live real-time Pokka Q8 run (`winning_run_pid11944_speech_78s.mp4`).

## 1. Preserved Files
- `avatar_live_stream.py` — Standalone bare-metal AvatarForcing live server (`SHA-256: 1288270bda505ea42121521d56196cbdd94f9b4e6b9c65d602f73cc850758f9f`).
- `winning_run_pid11944_speech_78s.mp4` — Verified 78.2 s live real-time Pokka Q8 stream from `EB-W` over LAN to `PE-DMLW` (`0` drops, `0` audio underflows, `0` sharp frame jumps across `1,955` frames, `4` smooth pause reanchors).
- `SHA256SUMS.txt` — Checksums for all preserved files.

## 2. Target Machine & Environment (`PE-DMLW`)
- **OS:** Native Windows 11 Pro (`10.0.26200`), NO WSL, NO VB-Cable, NO Windows mic libraries.
- **Hardware:** Intel i7-4790S (4C/8T), 31.9 GB RAM, NVIDIA GeForce GTX 1060 6GB (Pascal `sm_61`, NO Tensor Cores, NO `bfloat16`, `TORCH_COMPILE_DISABLE=1`).
- **GPU Driver:** NVIDIA `581.57` (keep locked — do not upgrade).
- **CUDA Toolkit:** `12.6.85`.
- **FFmpeg:** `9.0-full_build` on `PATH` (uses `libx264 -preset ultrafast -tune zerolatency` because driver `581.57` exposes NVENC API 13.0 while FFmpeg 9.0 expects 13.1).
- **Python (CRITICAL):** `C:\Users\px-wjt\AppData\Local\Python\pythoncore-3.11-64\python.exe` (this exact binary has the Windows Firewall Inbound Allow rule on `Private, Public`; do NOT use `...\Python\bin\python.exe`).
- **Network:** Ethernet LAN IP `192.168.16.31` (`Private` profile). Inbound TCP `1234` (raw PCM audio) and TCP `8080` (HTTP fMP4 viewer + `/caption` endpoint).

## 3. Setup From Scratch (Empty Folder)
1. Copy `avatar_live_stream.py` into an empty working folder on `PE-DMLW` (e.g., `C:\Users\px-wjt\AvatarStandalone\`).
2. Place the reference portrait image (e.g., `C:\Users\px-wjt\Downloads\wojciech_portrait_v3_512.png`, 512x512 PNG).
3. Run the launch command in Section 4. On first run, `avatar_live_stream.py` automatically creates `.avatar_live_stream_home\`, builds/installs the AvatarForcing native runtime, and downloads the required model weights. Subsequent runs skip setup and load the warm model in under 1.2 s.

## 4. Exact Winning Server Launch Command
```powershell
cd C:\Users\px-wjt\AvatarStandalone
& "C:\Users\px-wjt\AppData\Local\Python\pythoncore-3.11-64\python.exe" `
  "C:\Users\px-wjt\AvatarStandalone\avatar_live_stream.py" `
  --ref "C:\Users\px-wjt\Downloads\wojciech_portrait_v3_512.png" `
  --listen-tcp 0.0.0.0:1234 `
  --http-host 0.0.0.0 `
  --http-port 8080 `
  --record-mp4 auto `
  --record-raw-mp4 auto `
  --cfg-scale 1.0 `
  --nfe 3 `
  --dec-skip-levels 0 `
  --dec-stride 2
```
*(Optional: omit `--record-mp4 auto --record-raw-mp4 auto` in daily use if you do not want every session saved to `logs\`.)*

## 5. Key Baked-In Defaults (What Made This Run Work)
- **Clean 1:1 lockstep mode:** Zero frame repetition, zero artificial 1–2 s buffer, `0%` GPU idle when no audio client is connected.
- **Full overlapped-decoder drain** at startup and client disconnect (`queued_frames=0` before opening TCP `:1234`, eliminating the old 1,200 ms startup A/V lag).
- **Smooth pause reanchoring:** `live_reanchor_every=38` (~15 s), `live_reanchor_max_defer=75` (~30 s hard cap), `live_reanchor_fade="pixel"`, `live_reanchor_fade_frames=10` (400 ms RGB crossfade — eliminates long-run head shrink/fade without dark latent flashes or 1-frame posture snaps).
- **Connected pause stepping:** Silent chunks (`< -48 dBFS`) step cleanly on `LiveSchedule` idle so reanchors land naturally between sentences.
- **Continuous room-tone dither on model input only:** Subtle `-50 dBFS` pink noise mixed into `wav2vec2` input (never into the user's audio stream) so TTS digital zeros stay well-conditioned.
- **Permanent logs:** Written to `C:\Users\px-wjt\AvatarStandalone\logs\` (`.log` + `.jsonl` + optional recordings).

## 6. LAN Streaming & Viewer Contract
- **Audio input (`tcp://192.168.16.31:1234`):** Persistent raw TCP connection with `TCP_NODELAY`. Raw PCM `16,000 Hz`, mono, signed 16-bit little-endian (`s16le`, `32,000 B/s`), continuous ~20 ms (`640 B`) writes, exact `0x0000` digital zeros when idle.
- **Live viewer (`http://192.168.16.31:8080/`):** Synced fragmented MP4 (`avc1.42c01e` + `mp4a.40.2`, 512x512 @ 25 fps) over plain HTTP for Chrome on Windows and Android.
- **Captions (`POST http://192.168.16.31:8080/caption`):** JSON `{"text": "...", "delay_ms": 2200}`.

## 7. Verified Winning Run Numbers (`pid 11944`, 2026-12-27 15:18 CET)
- Duration: `77.24 s` (`2,472,320 B`, `32,008.4 B/s`, `rt=1.0x`)
- Chunks: `193` (`148` speech, `45` silent), `tcp_dt=[377.1..423.0] ms`, `max_q=1`, `timing_anomalies=0`
- Drops / underflows: `tcp=0`, `pacer=0`, `http=0`, `av_pcm_underflows=0`
- Model timing: `avg_step_ms=43.8` per frame step (~45%+ real-time GPU headroom on GTX 1060 6GB)
- Reanchors: `4` fired cleanly on silent pauses (`53.5–62.5 ms` each)
- Visual verification: `0` sharp frame jumps across `1,955` frames (`spikes_gt_10=0`), stable head scale, brightness, and sharpness from `0:00` to `1:18`.
