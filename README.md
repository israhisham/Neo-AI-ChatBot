# Neo AI

<img width="1346" height="1600" alt="neo_img" src="https://github.com/user-attachments/assets/3ece82b9-1240-423c-b01a-e97a9e0b0c78" />


Neo is a voice controlled desk robot built as an IoT project.
You talk to it, it thinks about what you said, answers out loud, and moves to match its mood (happy, sad, angry, confused and more).

It is based on an existing open idea that uses Google Gemini. We rebuilt it to run **fully offline on your own PC** with a local model through [Ollama](https://ollama.com), and rewrote a large part of both the Python and Arduino code.

> Original idea: [Neo: an AI Desktop Assistant (Instructables)](https://www.instructables.com/Neo-an-AI-Desktop-Assistant/)![Uploading neo_img.jpeg…]()


## How it works

```
Microphone -> Wake word -> Speech-to-text -> Ollama (local LLM) -> Text-to-speech -> Speaker
                                                   |
                                                   +-> emotion tag -> Arduino -> servos / display
```

1. **Wake word:** [openWakeWord](https://github.com/dscripka/openWakeWord) listens for the trigger phrase.
2. **Speech-to-text:** [RealtimeSTT](https://github.com/KoljaB/RealtimeSTT) with Whisper (`small.en`) turns your voice into text.
3. **Brain:** [Ollama](https://ollama.com) runs `qwen2.5:3b` locally. Neo replies with one short sentence ending in an emotion tag such as `(happy)` or `(sad)`.
4. **Voice:** [Piper](https://github.com/rhasspy/piper) turns the reply into speech (`en_US-ryan-high`).
5. **Body:** the emotion tag is sent over serial to the Arduino, which plays the matching animation or movement.

## What we changed from the original

- Replaced Gemini with a local Ollama model, so there is no API key, no internet needed and no cost per message
- Rewrote the Python code: wake word handling, timing logs, Piper integration and serial communication
- Changed the Arduino code: new states (wake word, thinking, idle) and new emotion reactions
- Tuned speech recognition settings to hear quiet speech more accurately
- Loads the AI model at startup so the first answer is not slow

## Hardware

| Part | Notes |
|------|-------|
| Arduino | Nano |
| Microphone & Speaker | Selected by name in `Neo.py`, I used my headphones for the input and output. |
| Servos / display / LEDs | 2x SG90 Servos, 0.96-inch OLED Display (I2C interface) |
| PC | Windows, runs everything except the movement |

## Arduino commands

The PC sends these text commands over serial (9600 baud, one per line):

| Command | Meaning |
|---------|---------|
| `wakeword` | Neo heard you and starts listening |
| `stopthink` | Neo stops the thinking animation |
| `idle` | Return to the resting state |
| `happy` `sad` `angry` `confused` `laugh` `shrug` | Emotions chosen by the AI |
| `wave` `point` `nod` | Extra gestures |

## Setup

### 1. Install the Python packages

```powershell
python -m venv neo
neo\Scripts\Activate.ps1
pip install RealtimeSTT pyserial sounddevice soundfile pyaudio requests torch
```

### 2. Install Ollama and the model

Download Ollama from [ollama.com](https://ollama.com), then run:

```powershell
ollama pull qwen2.5:3b
```

### 3. Download Piper

Download Piper for Windows from the [Piper releases](https://github.com/rhasspy/piper/releases) and the `en_US-ryan-high` voice (`.onnx` and `.onnx.json`). Arrange them like this next to `Neo.py`:

```
PC/
  Neo.py
  piper/
    piper.exe
    models/
      en_US-ryan-high.onnx
      en_US-ryan-high.onnx.json
  wakeword_models/
    ww1.onnx
    ww2.onnx
    ww3.onnx
```

### 4. Upload the Arduino code

Open the `.ino` file in the Arduino IDE and upload it to the board.

### 5. Edit the settings in `Neo.py`

- `microphone_name` and `speaker_name`: part of the device names as Windows shows them
- `COM3` in `serial_connect()`: the port your Arduino is on (see Device Manager)
- `MODEL`: the Ollama model to use

### 6. Run

```powershell
python PC/Neo.py
```

Wait for `System ready. Say the wakeword to activate.`

## Speed

On a CPU-only PC, Neo starts answering about 4 to 5 seconds after you stop talking. Roughly 3 seconds of that is speech recognition. 
An NVIDIA GPU makes it much faster, and the code uses it automatically when available. The `TIMING:` lines in the console show where the time goes.

Tips if you want it faster:
- Use a smaller Piper voice (`medium` instead of `high`)
- Use `qwen2.5:1.5b` instead of `3b`
- Use a GPU

## Built with

Python, Arduino, Ollama, Whisper (faster-whisper), RealtimeSTT, openWakeWord, Piper

## Download
A ready-to-run zip with Piper and the voice model included is available on the [Releases page](https://github.com/israhisham/Neo-AI-ChatBot/releases/tag/v1.0).
