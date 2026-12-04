import re
import wave
import math
import struct
import subprocess
import tempfile
import threading
from pathlib import Path

MIC_DEVICE = "plughw:CARD=Device,DEV=0"

WHISPER_DIR = Path.home() / "whisper.cpp"
WHISPER_CLI = WHISPER_DIR / "build/bin/whisper-cli"
WHISPER_MODEL = WHISPER_DIR / "models/ggml-base.en.bin"

RECORD_SECONDS = 6
MIN_AUDIO_LEVEL = 150


def audio_level(path):
    with wave.open(str(path), "rb") as audio:
        frames = audio.readframes(audio.getnframes())

    samples = struct.unpack(
        f"<{len(frames) // 2}h", frames
    )

    if not samples:
        return 0

    return math.sqrt(
        sum(s * s for s in samples) / len(samples)
    )


def build_response(text):
    from voice_assistant import (
        read_live_briefing,
        read_displayed_briefing,
        build_dashboard_message,
        format_alert
    )

    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    text = " ".join(text.split())

    if not re.search(r"\bdata cent(?:er|re)\b", text):
        return None

    if "dashboard" in text or "screen" in text:
        snapshot = read_displayed_briefing()

        if snapshot is None:
            return "The dashboard snapshot is unavailable."

        return build_dashboard_message(snapshot)

    briefing = read_live_briefing()

    if briefing is None:
        return (
            "Live monitoring data is unavailable or outdated. "
            "Current system health cannot be confirmed."
        )

    environment = briefing.get("environment", {})
    servers = briefing.get("servers", {})
    alerts = briefing.get("alerts", [])
    status = briefing.get("status", "UNKNOWN")

    match = re.search(
        r"\bserver\s+(one|two|three|1|2|3)\b", text
    )

    if match:
        numbers = {
            "one": 1, "two": 2, "three": 3,
            "1": 1, "2": 2, "3": 3
        }

        number = numbers[match.group(1)]
        server = servers.get(f"server_{number:02d}")

        if not server:
            return f"Server {number} data is unavailable."

        storage = server.get("storage", {})

        return (
            f"Server {number}. "
            f"CPU usage is {server.get('cpu_usage_percent', 'unknown')} percent. "
            f"Memory usage is {server.get('memory_usage_percent', 'unknown')} percent. "
            f"Disk usage is {storage.get('disk_usage_percent', 'unknown')} percent. "
            f"CPU temperature is {server.get('cpu_temperature_c', 'unknown')} degrees Celsius."
        )

    if any(word in text for word in (
        "alert", "anomalies", "issues", "problems"
    )):
        if not alerts:
            return "There are no active anomalies."

        return (
            f"There are {len(alerts)} active alerts. "
            + " ".join(format_alert(a) for a in alerts)
        )

    if "temperature" in text:
        value = environment.get("temperature_c")

        if value is None:
            return "Room temperature is unavailable."

        return f"Room temperature is {value} degrees Celsius."

    if "humidity" in text:
        value = environment.get("humidity_percent")

        if value is None:
            return "Humidity data is unavailable."

        return f"Room humidity is {value} percent."

    if any(word in text for word in (
        "status", "health", "summary"
    )):
        if alerts:
            return (
                f"Current system status is {status}. "
                + " ".join(format_alert(a) for a in alerts)
            )

        return (
            f"Current system status is {status}. "
            "There are no active anomalies."
        )

    return (
        "Please ask about system status, active alerts, "
        "room temperature, humidity, server metrics, "
        "or the dashboard."
    )


class VoiceListener:

    def __init__(self, speech):
        self.speech = speech
        self.stop_event = threading.Event()
        self.worker = threading.Thread(
            target=self.run,
            daemon=True
        )

    def start(self):
        self.worker.start()

    def stop(self):
        self.stop_event.set()
        self.worker.join(timeout=20)

    def speech_state(self):
        with self.speech.condition:
            return (
                self.speech.current_priority != -1
                or bool(self.speech.pending),
                self.speech.speech_generation
            )


    def handle_control(self, text):
        command = re.sub(r"[^a-z0-9 ]", " ", text.lower())
        command = " ".join(command.split())

        command = re.sub(
            r"^(?:hey )?data cent(?:er|re) ",
            "",
            command
        )

        if command in ("stop", "stop speaking", "stop talking"):
            self.speech.interrupt()
            return True

        if command in ("mute", "mute assistant"):
            self.speech.mute()
            return True

        if command in ("unmute", "resume", "resume speaking"):
            self.speech.unmute()
            return True

        return False

    def run(self):
        print("Microphone listener started.", flush=True)
        print("Voice controls enabled.", flush=True)

        while not self.stop_event.is_set():
            try:
                was_busy, generation = self.speech_state()

                with self.speech.condition:
                    muted = self.speech.muted

                duration = 2 if was_busy or muted else 6

                with tempfile.TemporaryDirectory() as directory:
                    audio = Path(directory) / "command.wav"

                    subprocess.run(
                        [
                            "arecord", "-q",
                            "-D", MIC_DEVICE,
                            "-f", "S16_LE",
                            "-r", "16000",
                            "-c", "1",
                            "-d", str(duration),
                            str(audio)
                        ],
                        check=True,
                        timeout=10
                    )

                    if self.stop_event.is_set():
                        break

                    if audio_level(audio) < MIN_AUDIO_LEVEL:
                        continue

                    result = subprocess.run(
                        [
                            str(WHISPER_CLI),
                            "-m", str(WHISPER_MODEL),
                            "-f", str(audio),
                            "-l", "en",
                            "-t", "3",
                            "-nt"
                        ],
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=30
                    )

                    text = result.stdout.strip()

                    if not text or self.stop_event.is_set():
                        continue

                    print(f"Heard: {text}", flush=True)

                    if self.handle_control(text):
                        continue

                    busy, current = self.speech_state()

                    if was_busy or busy or generation != current:
                        continue

                    with self.speech.condition:
                        if self.speech.muted:
                            continue

                    response = build_response(text)

                    if response:
                        with self.speech.condition:
                            if (
                                self.speech.speech_generation == generation
                                and self.speech.current_priority == -1
                                and not self.speech.pending
                                and not self.speech.muted
                                and not self.stop_event.is_set()
                            ):
                                self.speech.submit(response, priority=1)

            except Exception as error:
                print(f"Microphone error: {error}", flush=True)
                self.stop_event.wait(2)

        print("Microphone listener stopped.", flush=True)
