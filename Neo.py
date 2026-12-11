import subprocess
import os
import time
import glob
import serial
import re
import pyaudio
import sounddevice as sd
import soundfile as sf
import requests
import torch
from RealtimeSTT import AudioToTextRecorder


# ================== OLLAMA SETUP ==================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"

SYSTEM_PROMPT = (
    "You are Neo, a friendly AI assistant. "
    "Reply in exactly one short sentence. "
    "End with one of these, no exceptions: (happy) (sad) (angry) (confused) (laugh) (shrug). "
    "Example response: I am doing great today. (happy) "
    "Example response: That makes me feel bad. (sad) "
    "Example response: I am not sure about that. (confused) "
    "Never use square brackets. Never use emojis. Never use special characters except (!,.?)."
)

chat_history = []
http = requests.Session()  # reuse the connection to Ollama


# ================== PIPER SETUP ==================

base_dir = os.path.dirname(os.path.realpath(__file__))
piper_exe = os.path.join(base_dir, 'piper', 'piper.exe')
model_path = os.path.join(base_dir, 'piper', 'models/en_US-ryan-high.onnx')
output_dir = os.path.join(base_dir, 'output')
os.makedirs(output_dir, exist_ok=True)


# ================== AUDIO SETUP ==================

speaker_name = "Headphones"
microphone_name = "Neo Mic"
selected_device = None
piper_process = None
arduino = None

def find_speaker(speaker_name):
    global selected_device
    devices = sd.query_devices()
    selected_device = next((idx for idx, d in enumerate(devices)
                            if speaker_name in d['name'] and d['max_output_channels'] > 0), None)
    if selected_device is None:
        raise ValueError(f"Device '{speaker_name}' not found.")
    print(f"Using audio device: {devices[selected_device]['name']}")

def find_microphone_index(microphone_name):
    p = pyaudio.PyAudio()
    for i in range(p.get_device_count()):
        info = p.get_device_info_by_index(i)
        if microphone_name.lower() in info['name'].lower() and info.get('maxInputChannels') > 0:
            p.terminate()
            return i
    p.terminate()
    raise ValueError(f"Microphone '{microphone_name}' not found.")


# ================== SERIAL SETUP ==================

def _send_cmd(payload: bytes):
    if not arduino or not arduino.is_open:
        return
    arduino.reset_input_buffer()
    arduino.write(payload + b'\n')

    if arduino.in_waiting:
        print(arduino.readline().decode(errors="ignore").strip())

def serial_connect():
    global arduino
    arduino = serial.Serial(port='COM3', baudrate=9600, timeout=0.1)
    print('Waiting for Arduino boot...')
    time.sleep(2.0)  # Arduino Uno/Nano reboots when Serial opens

def wakewordactivation():
    _send_cmd(b'wakeword')

def stopthinking():
    _send_cmd(b'stopthink')

def idlemode():
    _send_cmd(b'idle')

def sendserial(command):
    allowed = {"sad", "angry", "happy", "confused", "laugh", "wave", "point", "nod", "shrug"}
    cmd = command.lower() if command.lower() in allowed else "happy"
    print(f"Sending command: {cmd}")
    _send_cmd(cmd.encode())

# ================== TEXT PARSE ==================

def extract_text(text):
    allowed = ["sad", "angry", "happy", "confused", "laugh", "wave", "point", "nod", "shrug"]
    emotion = "happy"

    # Accept both (round) and [square] brackets
    match = re.search(r'[\(\[](\w+)[\)\]]', text)
    if match:
        word = match.group(1).lower()
        if word in allowed:
            emotion = word
        text = re.sub(r'\s*[\(\[]\w+[\)\]]', '', text).strip()

    return text, emotion

def clean_for_tts(text):
    # Remove any bracketed words (round or square)
    text = re.sub(r'[\(\[]\w+[\)\]]', '', text)
    # Remove asterisks and square brackets
    text = re.sub(r'[\*\[\]]', '', text)
    # Remove non-ASCII characters
    text = text.encode('ascii', 'ignore').decode('ascii')
    # Collapse multiple spaces
    text = re.sub(r' +', ' ', text).strip()
    return text


# ================== STT ==================

serial_command = "happy"
is_speaking = False
speech_ended_at = None

def on_recording_start():
    if not is_speaking:
        wakewordactivation()

def on_recording_stop():
    global speech_ended_at
    speech_ended_at = time.perf_counter()

def log_time(label):
    """Print seconds elapsed since you stopped talking."""
    if speech_ended_at:
        print(f"TIMING: {label} at +{time.perf_counter() - speech_ended_at:.2f}s")

def process_input(text):
    if not text or not text.strip():
        print("DEBUG: empty text received, skipping")
        stopthinking()
        idlemode()
        return

    log_time("transcription done")
    print(f"Final Transcription: {text}")
    try:
        generate_response(text)
    except Exception as e:
        print(f"Unhandled error in generate_response: {e}")
    print("DEBUG: ready for next input")

def create_recorder(microphone_index):
    use_gpu = torch.cuda.is_available()
    stt_model = 'distil-large-v3' if use_gpu else 'small.en'
    print(f"Speech model: {stt_model} on {'GPU' if use_gpu else 'CPU'}")

    return AudioToTextRecorder(
        model=stt_model,
        device='cuda' if use_gpu else 'cpu',
        compute_type='int8_float16' if use_gpu else 'int8',
        language='en',
        beam_size=5 if use_gpu else 2,
        initial_prompt="Talking to Neo, a voice assistant.",
        # Voice detection: less aggressive, so quiet words are not dropped
        silero_sensitivity=0.4,
        webrtc_sensitivity=2,
        silero_deactivity_detection=True,
        # Timing
        post_speech_silence_duration=0.5,
        min_length_of_recording=0.5,
        min_gap_between_recordings=0,
        # Live transcription was only triggering the animation, so it is off
        enable_realtime_transcription=False,
        on_recording_start=on_recording_start,
        on_recording_stop=on_recording_stop,
        no_log_file=True,
        # Wake word
        wakeword_backend='oww',
        wake_words_sensitivity=0.5,
        openwakeword_model_paths="wakeword_models/ww1.onnx,wakeword_models/ww2.onnx,wakeword_models/ww3.onnx",
        wake_word_buffer_duration=1,
        input_device_index=microphone_index
    )


# ================== TTS ==================

def piper_persistent():
    global piper_process
    print("Starting Piper TTS...")
    piper_process = subprocess.Popen(
        [piper_exe, "--model", model_path, "--output_dir", output_dir],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,  # an unread stderr pipe can fill up and freeze Piper
        text=True,
        bufsize=1
    )

def maintain_audio_file_limit(directory, max_files=3):
    files = sorted(glob.glob(os.path.join(directory, "*.wav")), key=os.path.getctime)
    for f in files[:-max_files]:
        try:
            os.remove(f)
        except Exception as e:
            print(f"Error deleting {f}: {e}")

def play_audio(file_path, device_id=None):
    global is_speaking
    is_speaking = True
    stopthinking()
    time.sleep(0.05)  # Brief gap so Arduino parses 'stopthink' and emotion separately
    sendserial(serial_command)
    try:
        data, samplerate = sf.read(file_path)
        log_time("audio starts")
        sd.play(data, samplerate, device=device_id)
        sd.wait()
    except Exception as e:
        print(f"Error playing audio: {e}")
    finally:
        is_speaking = False
        idlemode()

def generate_audio_and_play(text, device_id=None):
    try:
        text = clean_for_tts(text)
        if not text:
            print("TTS input empty after cleaning, skipping.")
            stopthinking()
            idlemode()
            return
        print(f"TTS input: {text}")

        piper_process.stdin.write(text + "\n")
        piper_process.stdin.flush()

        # Piper prints the .wav path once the file is fully written
        wav_path = piper_process.stdout.readline().strip()
        if not wav_path:
            print("Piper returned no audio (did it crash?)")
            return

        play_audio(wav_path, device_id=device_id)
        maintain_audio_file_limit(output_dir)
    except Exception as e:
        print(f"TTS error: {e}")


# ================== OLLAMA LLM ==================

MAX_HISTORY_MESSAGES = 6

def generate_response(user_input):
    global serial_command, chat_history

    chat_history.append({"role": "user", "content": user_input})
    chat_history = chat_history[-MAX_HISTORY_MESSAGES:]

    try:
        r = http.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + chat_history,
                "stream": False,
                "keep_alive": -1,
                "options": {
                    "num_predict": 45,
                    "temperature": 0.5,
                    "stop": ["User:", "Human:", "\n"]
                }
            },
            timeout=60
        )
        r.raise_for_status()
        log_time("Ollama replied")

        response_text = r.json().get("message", {}).get("content", "").strip()
        first_line = response_text.split('\n')[0].strip()
        print(f"Neo: {first_line}")

        chat_history.append({"role": "assistant", "content": first_line})
        chat_history = chat_history[-MAX_HISTORY_MESSAGES:]

        remaining_text, emotion = extract_text(first_line)
        serial_command = emotion

        generate_audio_and_play(remaining_text, device_id=selected_device)

    except requests.exceptions.Timeout:
        print("DEBUG: Ollama timed out.")
        serial_command = "shrug"
        generate_audio_and_play("Sorry, I timed out.", device_id=selected_device)

    except Exception as e:
        print(f"Ollama error: {e}")
        serial_command = "shrug"
        generate_audio_and_play("Sorry, I cannot connect right now.", device_id=selected_device)

def warm_up_ollama():
    """Load the model at startup so the first question is not slow."""
    print("Loading AI model...")
    try:
        http.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                             {"role": "user", "content": "hi"}],
                "stream": False,
                "keep_alive": -1,
                "options": {"num_predict": 1}
            },
            timeout=180
        ).raise_for_status()
    except Exception as e:
        print(f"Could not load AI model: {e}")

# ================== MAIN ==================

def main():
    try:
        mic_index = find_microphone_index(microphone_name)
        print(f"Using microphone: {microphone_name} (Index: {mic_index})")
        find_speaker(speaker_name)
        serial_connect()
        piper_persistent()

        with create_recorder(mic_index) as recorder:
            warm_up_ollama()
            print("System ready. Say the wakeword to activate.")
            while True:
                try:
                    process_input(recorder.text())
                except Exception as e:
                    print(f"Recorder error: {e}")
                    time.sleep(0.5)

    except ValueError as e:
        print(e)
        exit(1)

    finally:
        print("Shutting down...")
        try:
            if piper_process:
                piper_process.stdin.close()
                piper_process.stdout.close()
                piper_process.terminate()
        except Exception as e:
            print(f"Cleanup error: {e}")
        print("Done.")


if __name__ == '__main__':
    main()