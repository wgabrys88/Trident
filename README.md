# Trident

Trident is a Windows desktop organism whose body is one Python file, [main.py](main.py). Each launch begins a **life**. The body starts Cursor, gives the first mind a view of the desktop and keeps a journal. The mind chooses what to do, when to request another turn and when to rest.

Speech and hearing are tools available to a turn. Launching the body leaves the microphone closed. A mind can call `speak()` and `listen()` when it wants a conversation.

> [!WARNING]
> Trident acts on the signed-in desktop. It runs Cursor with the sandbox disabled and answers permission requests automatically. It can use open accounts, send messages, change files and publish content. Screen captures, the launch sentence, tool output and journal entries may contain private information.

## Start a life

On the prepared machine, open PowerShell in the Trident folder. This command requests Grok 4.7 with extra-high reasoning effort and fast mode.

```powershell
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --model grok-4.7-xhigh-fast
```

To give the first mind an opening sentence, pass it as one PowerShell string.

```powershell
$prompt = 'Your opening words go here.'
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --model grok-4.7-xhigh-fast --sentence $prompt
```

| Argument | Default | Effect |
| --- | --- | --- |
| `--model` | `grok-4.7-medium-fast` | Sets the model family, reasoning effort and fast mode for each new Cursor session in the life. The account must support the requested settings. |
| `--sentence` | Empty | Supplies `owner_said` to the first prompt once. The journal records it. |
| `--work` | Folder containing `main.py` | Selects the workspace for memory, journals, evidence and Cursor state. A different folder gives a copy its own state. Copies share the physical desktop and audio worker. |

The initial launch and any requested rebirth use the same Python executable. The flags suppress bytecode writes, stream console output immediately and select UTF-8. Press **Ctrl+C** in the life’s console to interrupt it or cancel a pending rebirth during the wait.

## What happens during a life

1. **Birth.** The body creates a journal and an evidence folder, then starts Cursor through the Agent Client Protocol (ACP). It requests a turn for the mind named `trident` with a screenshot of the whole desktop.
2. **Turns.** Each mind is a named Cursor session. Calling `wake()` with the same name queues another turn after the current one. Different names can work concurrently. A turn gets the requested views and a state record with the time, note, life ID and active minds.
3. **Memory.** When `memory.png` exists in the workspace, each new mind sees it. A continuing mind sees it again when the file’s modification time advances. The body saves a copy of each version it shows. A life can also leave ordinary files for later lives.
4. **Rest.** Once no turn is running or waiting, the body ends the Cursor process tree and records the outcome. A mind can edit the body during a life. The next launch runs the saved version of `main.py`.

### Rebirth

`rebirth(seconds)` sets a delay **after rest**. It leaves the current turn running. For example, `rebirth(600)` waits ten minutes after the life finishes. `rebirth()` requests an immediate restart after rest, and `rebirth(None)` cancels the request. The last request the body reads wins.

A clean rest with a pending request starts a new console using the same model setting and workspace. The next life starts with fresh sessions and no launch sentence. Each life makes its own rebirth decision. An error that ends a life cancels its pending rebirth.

## Using the body from a turn

The first prompt for a mind lists the public helpers, their signatures and their docstrings. It also gives the interpreter and import path for scripts. A script running in the Trident folder can use the following form.

```python
import main as body

print(body.now(), body.screen())
body.wake('trident', 'Look at the current desktop.', see='screen')
```

The body sets `TRIDENT_WAKES` for scripts it starts through Cursor. Helpers that rely on the current life, including `wake()` and `rebirth()`, use that path.

| Purpose | Helpers |
| --- | --- |
| Request a turn or another life | `wake`, `rebirth` |
| Read local time and journal headings | `now`, `records` |
| Inspect the desktop and prepare images | `screen`, `capture`, `image` |
| Ask Jev for a typed decision or a position | `decide`, `locate` |
| Find and manage windows | `windows`, `focus`, `place`, `close` |
| Coordinate use of the mouse and keyboard | `hands` |
| Move the pointer, draw and scroll | `click`, `stroke`, `curve`, `wheel` |
| Send key combinations and type text | `keys`, `write` |
| Speak and hear English | `speak`, `listen` |

Desktop coordinates are physical pixels across all monitors. A region is `(left, top, width, height)`. The `body.hands()` context manager holds a shared Windows mutex for scripts that cooperate with it.

Jev is `typesafe/jev-1.14` on OpenRouter. `decide()` sends the supplied evidence and questions for probability, choice, score or bounding-box judgments. `locate()` sends an image and returns pixel coordinates along with a presence probability. These calls can send text and images off the machine.

## Speech and hearing

```python
import main as body

body.speak("Hello. Can you hear me?")
words = body.listen(seconds=60)
print(words)
```

**Speaking.** `speak(text, voice='')` streams English speech sentence by sentence. Chatterbox Nano T3 and Turbo S3Gen use Vulkan. The default reference is `.venv\voices\reference.wav`. To clone a different voice for a call, supply a reference WAV you have permission to use.

```python
body.speak("This uses another reference.", voice=r"D:\Voices\speaker.wav")
body.speak("This uses the default reference again.")
```

The worker reuses the selected reference until its path changes. Loading the models or switching references can take longer than subsequent calls.

**Listening.** `listen(seconds=60)` returns one English transcript. The timeout covers the wait for speech to begin. If that wait expires, the result is an empty string. Once speech begins, the helper waits for the utterance to finish. Silero detects speech and Parakeet TDT 0.6B v3 transcribes it locally on the CPU.

**Barge-in.** During playback the worker compares microphone audio with the outgoing signal to reduce echo. Detected speech cuts playback short. Call `listen()` next to collect the interruption. The worker holds one pending utterance, and another `speak()` call replaces it. The calling mind decides what to do with the words.

### Audio devices and VB-CABLE

The first audio call starts a separate Python worker. Scripts reach it through the Windows named pipe `\\.\pipe\Trident-audio`. It serves one request at a time and keeps loaded models available across scripts. The audio stream opens for a call and closes afterward. The worker can remain in memory after a life rests.

The worker selects the default WASAPI input and output **when it starts**. It uses a 48 kHz duplex stream with 480-frame blocks. Choose the desired Windows defaults before the first audio call. A running worker keeps its selected device IDs across calls and rebirths.

[VB-CABLE](https://vb-audio.com/Cable/) is optional. Its two endpoint names describe opposite ends of one audio path.

| Direction | Playback device | Recording device |
| --- | --- | --- |
| Send Trident’s voice to another app | Trident plays to `CABLE Input` | The other app selects `CABLE Output` as its microphone |
| Hear another app through Trident | The other app plays to `CABLE Input` | Trident records from `CABLE Output` |

These are alternative uses of one cable. Independent two-way digital audio needs a separate return path. Check the routing before going live to avoid feeding the outgoing voice back into the input.

## Local setup

Git tracks only `main.py`, `README.md` and `.gitignore`. A fresh clone needs the local environment, account configuration and speech assets supplied separately.

| Component | Prepared setup |
| --- | --- |
| Desktop | Windows with an interactive session |
| Interpreter | `.venv\Scripts\python.exe` running Python 3.11.9 |
| Packages | Pillow 13.0.0, CrispASR 0.8.61+vulkan, NumPy 2.4.6 and sounddevice 0.5.6 |
| Cursor | The CLI at `%LOCALAPPDATA%\cursor-agent\agent.ps1`, a signed-in workspace configuration and access to the chosen model |
| Jev | An OpenRouter key stored alone in `..\.env`, one directory above the body |
| Voice hardware | WASAPI capture and stereo playback at 48 kHz, with Vulkan available for synthesis |

The audio worker expects these files relative to the body.

```text
.venv/
  models/
    parakeet-tdt-0.6b-v3-q8_0.gguf
    ggml-silero-v6.3.0.bin
    chatterbox-nano-t3-q8_0.gguf
    chatterbox-turbo-s3gen-q8_0.gguf
  voices/
    reference.wav
```

## Workspace files

| Path | Contents |
| --- | --- |
| `memory.png` | The image the organism can create and revise between turns and lives |
| `life_<id>.md` | A life’s journal, including turns, tool activity and the final rest record |
| `evidence\<id>\wakes.jsonl` | Requests for turns and rebirth |
| `evidence\<id>\` | Screenshots, copies of memory images and files created during the life |
| `agent\` | Private Cursor configuration and data for the workspace |

When a new workspace lacks a Cursor configuration, the body can copy the existing configuration from the body’s folder. Treat copies as private workspaces. Keep credentials, journals, screenshots, recordings, model weights and local environments out of Git.

## Offline checks

From the repository folder, these commands check syntax and imports without starting a life or opening an audio stream.

```powershell
& .\.venv\Scripts\python.exe -m py_compile main.py
& .\.venv\Scripts\python.exe -B -c "import ast, pathlib; ast.parse(pathlib.Path('main.py').read_text(encoding='utf-8')); import main, crispasr, numpy, sounddevice; from PIL import Image, ImageGrab"
```

On 22 December 2026 the prepared machine passed the syntax, import and WASAPI format checks. Offline library probes detected and transcribed speech from the reference clip and produced streamed 24 kHz speech in memory. Those checks leave live ACP sessions, room echo, interruption timing, alternate speakers and audio routing between applications unverified.
