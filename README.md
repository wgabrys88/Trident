# Trident

Trident is a two-computer talking-head system. A Windows laptop runs the organism and the voice stack. A second computer with an NVIDIA GPU runs the avatar server. Speech is synthesized on the laptop and sent as 16 kHz PCM. The NVIDIA computer renders the face and serves a browser viewer.

Setup lives in `setup_trident.py`. A life lives in `main.py` and `helpers.py`. The avatar server lives in `avatar/avatar_live_stream.py`.

## Architecture

| Computer | Role |
|---|---|
| Laptop | Runs `main.py` and `helpers.py`. Synthesizes speech with Pokka Q8 and streams PCM to the avatar server. |
| NVIDIA computer | Runs `avatar/avatar_live_stream.py`. Listens for PCM, renders the talking head, serves the viewer. |

Start the NVIDIA server first. Then start the laptop sender. If TCP 1234 is down, laptop `speak()` fails. TCP connect is one attempt. A send failure is not retried.

Keep these files in the folder beside this repository. Do not commit them:

- `wojciech_portrait.png` — face-centred 512x512 portrait
- `reference.wav` — laptop voice clone source
- `.env` — OpenRouter key, raw key only

The laptop reads `reference.wav` and `.env` from that folder. The avatar server reads the portrait from the same folder unless `--ref` is passed.

## Living branch

```powershell
git clone --branch runner-h-self-evolve --single-branch https://github.com/wgabrys88/Trident.git Trident
```

`main` does not contain `avatar/`. Use `runner-h-self-evolve`.

## Setup

`setup_trident.py` chooses the computer from `nvidia-smi`. It does not start `main.py`, `helpers.py`, or the avatar server.

On the laptop it needs Python 3.12 or newer. It creates `.venv` beside this file, installs Pokka Q8 and the hearing stack, downloads Parakeet and Silero, and stops. Pocket-TTS is not downloaded.

On the NVIDIA computer it checks `git`, `cmake`, `ffmpeg`, `nvidia-smi`, CUDA `nvcc`, Visual Studio `vcvars64.bat`, and `ninja`. It then builds `avatarforcing.dll` and downloads `avatarforcing-f16.gguf` into `avatar/.avatar_live_stream_home` unless that home is already ready. A home is ready only when `.ready` records commit `193d102b91ccc5e8b77d8508749acfc234936228` and the GGUF SHA-256 is `273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d`. Use F16.

```powershell
python -B setup_trident.py
```

## NVIDIA avatar server

The server is stdlib Python. From the repository root on the NVIDIA computer:

```powershell
python -B avatar/avatar_live_stream.py
```

A bare launch listens on TCP `0.0.0.0:1234` and HTTP `0.0.0.0:8080`. `--home` may point at another ready home. `--ref` may point at another 512x512 portrait. Any other portrait size is rejected.

Default live settings:

- Headerless 16000 Hz mono signed 16-bit little-endian PCM
- `--cfg-scale 1.0 --nfe 3 --dec-skip-levels 0 --dec-stride 1`
- HTTP encoder `libx264`
- Overlap on
- HTTP pacer on

`--nfe 2` is rejected by the model. `--dec-skip-levels 1` softens the face. `--no-overlap` is slower. `--no-realtime-pacer` emits HTTP blocks in lockstep with the model.

`python -B avatar/avatar_live_stream.py --help` lists every flag.

### TCP audio

The laptop keeps one persistent raw TCP connection with `TCP_NODELAY`. It writes 20 ms / 640-byte frames. While connected and idle it sends digital zeros.

The laptop sends a synthesized utterance as soon as it is queued, then idle zeros on the 20 ms clock. The server gathers TCP bytes into 400 ms chunks. A chunk quieter than `-48 dBFS` is silence. Speech chunks are held until a silent chunk ends the utterance, then that whole utterance goes through one `push_phrase`. Pink noise at `-50 dBFS` is mixed into the wav2vec2 input of that utterance only. The viewer audio stays the original PCM. A quiet gap does not interrupt or reanchor.

### Native idle

When no speech is arriving, the server steps AvatarForcing native idle. Frames that no phrase covers take the GGUF `audio.idle` features: wav2vec2 on 5 s of pink-noise room tone. Frame `f` uses idle row `(f + 50) mod 125`. Silent connected chunks and a disconnected sender both keep stepping that native idle. The server does not replay a cached RGB loop.

### Viewer pacer

The HTTP pacer emits one 400 ms fMP4 block every 400 ms on a monotonic clock. Native idle and speech frames are spaced across each block so the viewer stays at 25 fps when the GPU is slower than real time. Live TCP audio is queued and played with those blocks. Speech playback starts only after an open-mouth utterance frame is ready; closed-mouth speech frames stay on the idle path, and leading quiet samples are dropped so the audio onset meets that mouth motion. If no new model frame is ready, the pacer holds the last frame for that block.

On the laptop, open the viewer at `http://127.0.0.1:8080/` while `helpers.py` is running. That laptop viewer logs each received fMP4 packet, then the audio and video track packets, before Chrome displays them. Check the NVIDIA server at `http://<nvidia-lan-ip>:8080/health`.

Each live server run writes `avatar/logs/avatar_live_<run_id>/`. That directory holds arrived and played 16 kHz PCM flushed packet by packet, the float32 phrases that enter `push_phrase` with sample count and start frame, interrupt and reanchor calls, generated and played WebP frames, per-frame media time and Unix time, operational events, and `manifest.json`. WAV copies of the PCM streams are written on a clean close.

The viewer is a muted autoplay MSE player for the live fMP4 stream. Captions arrive as `POST /caption` with JSON `{"text":"..."}`. `GET /caption` returns `{"text","seq","media_time"}`. The page shows each caption when `video.currentTime` reaches that media time.

### Reanchor

The live session reanchors so a long call does not drift away from the portrait. On `--listen-tcp` the defaults are the published live-app values:

- Idle reanchor after 112 steady blocks, when no phrase covers the block
- Forced reanchor after 162 steady blocks, including during continuous speech
- Latent motion fade of 25 frames after the reanchor

A reanchor resets the caches and runs a fresh primer. The new primer can change pose and eyes. `--reanchor-every` overrides the idle count. File and stdin modes leave reanchor off unless that flag is set.

## Laptop voice

After setup, `helpers.py` can run without starting a Trident life:

```powershell
python -B helpers.py --say "NVIDIA voice check."
```

A life is:

```powershell
python -B main.py
```

`helpers.py` synthesizes with Pokka Q8 (`from_pretrained()`, `temp=0.25`, `lang=en`, `variety=en-US`) and streams PCM to the avatar server. Each speech run writes the sent 16 kHz PCM flushed packet by packet, the received fMP4 stream packets, the split audio and video track packets, chunk timestamps, operational events, and `manifest.json` under `avatar/logs/helpers_<run_id>/`. After the send queue empties, helpers keeps the TCP pacer and the receive logger open until NVIDIA `/health` reports the delayed stream drained and one later fragment has arrived. Receive files are flushed as packets arrive, so a hang still leaves them. A WAV copy of the sent PCM is written on a clean close. `encode_voice` uses 5.0 s of `reference.wav`, or the full clip when `--max-ref-seconds <= 0`. Live `say_stream()` uses preroll 30 on the first phrase and 0 after that. Standalone `--say` synthesizes the first sentence, then the next sentence, before sending, so the TCP clock stays filled. Hearing uses WASAPI, Silero, and Parakeet. Captions go to `http://<avatar-host>:8080/caption` unless `TRIDENT_AVATAR_CAPTION_URL` is set.

`helpers.py` defaults the avatar host from `TRIDENT_AVATAR_HOST` and the port from `TRIDENT_AVATAR_PORT`. Point those at the NVIDIA computer's LAN address.

A life also needs `reference.wav`, `.env`, and Cursor's command-line agent. Startup `ensure_voice()` and the startup speak run inside the life `try`.

`avatar/pokka_tcp_sender.py` is the archived standalone sender. A life uses `helpers.py`.

## Tracked files

| File | Purpose |
|---|---|
| `setup_trident.py` | Laptop or NVIDIA setup. Then stops |
| `main.py` | Organism body, heartbeat, and a life |
| `helpers.py` | Pokka Q8 voice stack, hearing, TCP sender, captions. Independently runnable after setup |
| `avatar/avatar_live_stream.py` | NVIDIA avatar server |
| `avatar/run_log.py` | Live-run media logger used by the avatar server and helpers.py |
| `avatar/laptop_receive.py` | Laptop receive logger and viewer for the NVIDIA fMP4 stream |
| `avatar/pokka_tcp_sender.py` | Archive standalone sender |
| `avatar/ebw-requirements-lock.txt` | Archive laptop package lock |
| `README.md` | This file |
| `.gitignore` | Tracked-file allowlist |
