# Trident

Trident is a living organism on a Windows laptop. Its body is `main.py` and `helpers.py`. Speech does not play on the laptop speakers. The laptop streams 16 kHz PCM to a talking-head server on a second computer with an NVIDIA GPU.

This README describes the living two-computer system. Setup lives in `setup_trident.py`. A life lives in `main.py` and `helpers.py`. The avatar server lives in `avatar/avatar_live_stream.py`.

## Architecture

| Computer | Role |
|---|---|
| Laptop | Runs `main.py` and `helpers.py`. Synthesizes speech with Pokka Q8 and sends it to the avatar server. |
| NVIDIA computer | Runs `avatar/avatar_live_stream.py`. Listens for PCM, renders the talking head, serves the viewer. |

Start the NVIDIA server first. Then start the laptop sender. If TCP 1234 is down, laptop `speak()` fails. TCP connect is one attempt. A send failure is not retried.

Do not commit the portrait, `reference.wav`, or the OpenRouter key. Those files stay in the Jarvis folder beside this repository:

- `../wojciech_portrait.png` — face-centred 512x512 portrait
- `../reference.wav` — laptop voice clone source
- `../.env` — OpenRouter key, raw key only

The laptop reads `reference.wav` and `.env` from that Jarvis folder. The avatar server reads the portrait from the same folder unless `--ref` is passed.

## Living branch

```powershell
git clone --branch runner-h-self-evolve --single-branch https://github.com/wgabrys88/Trident.git Trident
```

`main` does not contain `avatar/`. Use `runner-h-self-evolve`.

## NVIDIA avatar server

The server is stdlib Python. It needs `git`, `cmake`, `ffmpeg`, `nvidia-smi`, and a CUDA-capable NVIDIA GPU. First run also needs `nvcc`, Visual Studio `vcvars64.bat`, and `ninja` after that vcvars environment.

From the repository root on the NVIDIA computer:

```powershell
python -B setup_trident.py
python -B avatar/avatar_live_stream.py
```

`setup_trident.py` checks the avatar tools, then builds `avatarforcing.dll` and downloads `avatarforcing-f16.gguf` into `avatar/.avatar_live_stream_home` unless that home is already ready. It does not start the server. A home is ready only when `.ready` records commit `193d102b91ccc5e8b77d8508749acfc234936228` and the GGUF SHA-256 is `273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d`. Use F16. Do not switch to Q8_0.

`--home` may point at another ready home. `--ref` may point at another 512x512 portrait. The server rejects any other portrait size.

Default live launch:

- TCP `0.0.0.0:1234` for headerless 16000 Hz mono signed 16-bit little-endian PCM
- HTTP `0.0.0.0:8080` for the viewer, `GET /health`, and `POST /caption` with JSON `{"text":"..."}`
- `--cfg-scale 1.0 --nfe 3 --dec-skip-levels 0 --dec-stride 1`
- HTTP encoder `libx264`
- HTTP pacer on: one 400 ms fMP4 block every 400 ms, using native idle and speech frames
- Overlap stays on. `--nfe 2` is rejected by the model. `--dec-skip-levels 1` softens the face. `--no-overlap` measured slower than real time on this GPU. `--no-realtime-pacer` restores lockstep emission.

Laptop audio contract: persistent raw TCP, `TCP_NODELAY`, 20 ms / 640-byte frames, idle zeros while connected. When no speech is arriving, the server steps AvatarForcing native idle from the GGUF `audio.idle` features. Captions: `POST /caption` with JSON `{"text":"..."}`. The viewer shows each caption on the fMP4 media clock with the matching speech.

Open the viewer at `http://<nvidia-lan-ip>:8080/`. Check `http://<nvidia-lan-ip>:8080/health`.

`python -B avatar/avatar_live_stream.py --help` lists every flag.

Measured on the NVIDIA GTX 1060 6GB on 27 December 2026, F16, overlap on, 3.2 s clip, `avg_block_ms` is one 10-frame / 400 ms step:

| Flags | avg_block_ms | peak VRAM |
|---|---|---|
| nfe 3, cfg 1.0, skip 0, stride 1 | 257.5 | 2849 MiB |
| nfe 3, cfg 1.0, skip 0, stride 2 | 168.1 | 2333 MiB |
| nfe 3, cfg 1.0, skip 0, stride 3 | 110.3 | 2077 MiB |
| nfe 3, cfg 1.0, skip 1, stride 1 | 189.2 | 2209 MiB |
| nfe 6, cfg 1.6, skip 0, stride 1 | 355.9 | 2853 MiB |
| nfe 3, cfg 1.0, skip 0, stride 2, `--no-overlap` | 417.1 | 2213 MiB |

Skip 0 keeps a sharp 512 decode. Stride 1 stays under the 400 ms block budget and decodes every frame.

A live TCP run of the default flags on the same day measured `avg_step_ms=134.8` and `max_step_ms=382.1` across 9 blocks, with 0 audio underflows.

## Laptop life

The laptop needs Python 3.12 or newer. Setup is `setup_trident.py`: it recreates a pre-3.12 `.venv`, installs `pokka-tts==1.0.8` with the hearing packages, downloads Parakeet and Silero only, and stops. Pocket-TTS is not downloaded. `main.py` and `helpers.py` do not create `.venv`.

```powershell
python -B setup_trident.py
```

After setup, `helpers.py` can be run directly and does not start a Trident life. Standalone speech is:

```powershell
python -B helpers.py --say "NVIDIA voice check."
```

A life is:

```powershell
python -B main.py
```

`helpers.py` synthesizes with Pokka Q8 (`from_pretrained()`, `temp=0.25`, `lang=en`, `variety=en-US`) and streams PCM to the avatar server. `encode_voice` uses 5.0 s of `reference.wav`, or the full clip when `--max-ref-seconds <= 0`. Live `say_stream()` uses preroll 30 on the first phrase and 0 after that. Hearing uses WASAPI, Silero, and Parakeet. Captions go to `http://<avatar-host>:8080/caption` unless `TRIDENT_AVATAR_CAPTION_URL` is set.

`helpers.py` defaults the avatar host from `TRIDENT_AVATAR_HOST` and the port from `TRIDENT_AVATAR_PORT`. Point those at the NVIDIA computer's LAN address.

A life also needs `../reference.wav`, `../.env`, and Cursor's command-line agent. Startup `ensure_voice()` and the startup speak run inside the life `try`.

## What each tracked file is

| File | Purpose |
|---|---|
| `setup_trident.py` | Laptop or NVIDIA setup. Laptop creates `.venv`. NVIDIA checks tools and prepares the avatar home. Then stops |
| `main.py` | Organism body, heartbeat, and a life |
| `helpers.py` | Pokka Q8 voice stack, hearing, TCP sender, captions. Independently runnable after setup |
| `avatar/avatar_live_stream.py` | NVIDIA avatar server |
| `avatar/pokka_tcp_sender.py` | Archive standalone sender; a life uses `helpers.py` |
| `README.md` | This file |
| `.gitignore` | Tracked-file allowlist |
