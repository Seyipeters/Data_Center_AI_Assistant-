import json
import re
import sys
import time
import subprocess
import tempfile
import threading

from pathlib import Path
from datetime import datetime, timezone


# ==========================================
# Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

VOICE_MODEL = (
    Path.home()
    / "piper-voices"
    / "en_US-lessac-medium.onnx"
)

SPEAKER_DEVICE = "plughw:CARD=UACDemoV10,DEV=0"

LIVE_BRIEFING_PATH = BASE_DIR / "data" / "briefing.json"

DISPLAYED_BRIEFING_PATH = (
    BASE_DIR / "data" / "displayed_briefing.json"
)

MAX_DATA_AGE = 30
POLL_INTERVAL = 2


# ==========================================
# Priority-based speech engine
# ==========================================

class SpeechEngine:

    def __init__(self):
        self.condition = threading.Condition()
        self.pending = []
        self.process = None
        self.current_priority = -1
        self.speech_generation = 0
        self.muted = False
        self.cancelled = False
        self.stopped = False

        self.worker = threading.Thread(
            target=self.run,
            daemon=True
        )

        self.worker.start()

    def submit(self, message, priority=0):
        with self.condition:
            if self.stopped:
                return

            if self.muted and priority < 3:
                return
            if priority > 0:
                self.pending = [
                    item for item in self.pending
                    if item[0] > 0
                ]

            self.pending.append((priority, message))

            self.pending.sort(
                key=lambda item: item[0],
                reverse=True
            )

            if priority > self.current_priority:
                self.cancelled = True

                if self.process is not None:
                    if self.process.poll() is None:
                        self.process.terminate()

            self.condition.notify()


    def interrupt(self):
        with self.condition:
            self.pending = [
                item for item in self.pending
                if item[0] >= 3
            ]

            if 0 <= self.current_priority < 3:
                self.cancelled = True

                if self.process is not None:
                    try:
                        if self.process.poll() is None:
                            self.process.terminate()
                    except ProcessLookupError:
                        pass

            self.condition.notify_all()

        print("Voice control: speech interrupted.", flush=True)

    def mute(self):
        with self.condition:
            self.muted = True
            self.interrupt()

        print("Voice control: muted.", flush=True)

    def unmute(self):
        with self.condition:
            self.muted = False

        print("Voice control: enabled.", flush=True)
        self.submit("Voice announcements enabled.", priority=1)

    def execute(self, command, message=None):
        with self.condition:
            if self.cancelled or self.stopped:
                return False

            self.process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE
                if message is not None else None,
                text=True
            )

            process = self.process

        process.communicate(input=message)

        with self.condition:
            self.process = None

            return (
                process.returncode == 0
                and not self.cancelled
                and not self.stopped
            )

    def speak(self, message):
        print(f"Assistant: {message}", flush=True)

        with tempfile.TemporaryDirectory() as directory:
            audio_file = Path(directory) / "speech.wav"

            try:
                success = self.execute(
                    [
                        sys.executable,
                        "-m",
                        "piper",
                        "--model",
                        str(VOICE_MODEL),
                        "--output_file",
                        str(audio_file)
                    ],
                    message
                )

            except OSError:
                success = False

            if self.cancelled or self.stopped:
                return

            if not success:
                print("Using eSpeak fallback.")

                success = self.execute([
                    "espeak-ng",
                    "-v", "en-us",
                    "-s", "150",
                    "-w", str(audio_file),
                    message
                ])

            if success:
                self.execute([
                    "aplay",
                    "-D",
                    SPEAKER_DEVICE,
                    str(audio_file)
                ])

    def run(self):
        while True:
            with self.condition:
                while not self.pending and not self.stopped:
                    self.condition.wait()

                if self.stopped:
                    return

                priority, message = self.pending.pop(0)

                self.current_priority = priority
                self.speech_generation += 1
                self.cancelled = False

            try:
                self.speak(message)

            except Exception as error:
                print(f"Speech error: {error}")

            finally:
                with self.condition:
                    self.current_priority = -1

    def stop(self):
        with self.condition:
            self.stopped = True
            self.cancelled = True
            self.pending.clear()

            if self.process is not None:
                if self.process.poll() is None:
                    self.process.terminate()

            self.condition.notify_all()

        self.worker.join(timeout=5)


# ==========================================
# Read monitoring information
# ==========================================

def read_json(path):
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, dict) else None

    except (OSError, ValueError):
        return None


def read_live_briefing():
    briefing = read_json(LIVE_BRIEFING_PATH)

    if briefing is None:
        return None

    try:
        if not briefing.get("data_fresh"):
            return None

        now = datetime.now(timezone.utc)

        for field in ("generated_at", "reading_timestamp"):
            timestamp = datetime.fromisoformat(
                briefing[field]
            )

            age = (now - timestamp).total_seconds()

            if age > MAX_DATA_AGE or age < 0:
                return None

        if briefing.get("status") not in (
            "NORMAL", "WARNING", "CRITICAL"
        ):
            return None

        if not isinstance(briefing.get("alerts"), list):
            return None

        if not all(
            isinstance(alert, str)
            for alert in briefing["alerts"]
        ):
            return None

        return briefing

    except (ValueError, KeyError, TypeError):
        return None


def read_displayed_briefing():
    return read_json(DISPLAYED_BRIEFING_PATH)


# ==========================================
# Natural language formatting
# ==========================================

def format_alert(alert):
    message = alert.replace(
        "CRITICAL:", "Critical alert.", 1
    ).replace(
        "WARNING:", "Warning.", 1
    )

    message = re.sub(
        r"server_(\d+)",
        lambda match: f"Server {int(match.group(1))}",
        message
    )

    replacements = {
        "high CPU usage:": "has high CPU usage of",
        "high memory usage:": "has high memory usage of",
        "CPU overheating:": "is overheating at",
        "high CPU temperature:": "has a high CPU temperature of",
        "disk usage:": "disk usage is",
        "disk health:": "disk health is",
        "high disk temperature:": "has a high disk temperature of",
        "high network latency:": "has high network latency of"
    }

    for original, replacement in replacements.items():
        message = message.replace(original, replacement)

    message = message.replace("%", " percent")

    message = re.sub(
        r"\bC\b", "degrees Celsius", message
    )

    message = re.sub(
        r"\bms\b", "milliseconds", message
    )

    message = re.sub(
        r"\b(\d+)\.0\b", r"\1", message
    )

    return message.rstrip(".") + "."


def get_alert_id(alert):
    if alert.count(":") >= 2:
        return alert.rsplit(":", 1)[0].strip()

    return alert.strip()



def build_dashboard_message(snapshot):
    briefing = snapshot.get("briefing")

    if not isinstance(briefing, dict):
        return "The dashboard shows unknown system status."

    status = briefing.get("status", "UNKNOWN")
    environment = briefing.get("environment", {})
    servers = briefing.get("servers", {})
    alerts = briefing.get("alerts", [])

    parts = [
        f"Data center dashboard update. System status is {status}."
    ]

    temperature = environment.get("temperature_c")
    humidity = environment.get("humidity_percent")

    if temperature is not None:
        parts.append(
            f"Room temperature is {temperature} degrees Celsius."
        )

    if humidity is not None:
        parts.append(f"Humidity is {humidity} percent.")

    for number in range(1, 4):
        server = servers.get(f"server_{number:02d}")

        if not server:
            parts.append(f"Server {number} data is unavailable.")
            continue

        storage = server.get("storage", {})

        parts.append(
            f"Server {number}. "
            f"CPU usage is {server.get('cpu_usage_percent', 'unknown')} percent. "
            f"Memory usage is {server.get('memory_usage_percent', 'unknown')} percent. "
            f"Disk usage is {storage.get('disk_usage_percent', 'unknown')} percent. "
            f"CPU temperature is {server.get('cpu_temperature_c', 'unknown')} degrees Celsius."
        )

    if status == "NORMAL" and not alerts:
        parts.append("There are no active anomalies.")
    elif status == "UNKNOWN":
        parts.append("Current system health cannot be confirmed.")
    elif alerts:
        parts.append(f"There are {len(alerts)} active alerts.")

    return " ".join(parts)


def main():
    print("Data Center AI Assistant started.")
    print("Live monitoring interval: 2 seconds")

    from voice_input import VoiceListener
    speech = SpeechEngine()
    listener = VoiceListener(speech)
    listener.start()

    previous_alerts = set()
    previous_status = None
    last_displayed_at = None

    try:
        while True:

            # Read current monitoring information
            briefing = read_live_briefing()

            if briefing is None:
                status = "UNKNOWN"
                alerts = []

            else:
                status = briefing["status"]
                alerts = briefing["alerts"]

            current_alerts = {
                get_alert_id(alert)
                for alert in alerts
            }

            # Announce new or escalated anomalies
            for alert in alerts:

                if get_alert_id(alert) not in previous_alerts:

                    priority = (
                        3 if alert.startswith("CRITICAL")
                        else 2
                    )

                    speech.submit(
                        format_alert(alert),
                        priority
                    )

            # Detect unavailable monitoring data
            if status == "UNKNOWN":
                if previous_status != "UNKNOWN":

                    speech.submit(
                        "Warning. Live monitoring data "
                        "is unavailable or outdated. "
                        "Current system health cannot be confirmed.",
                        priority=2
                    )

            # Announce system recovery
            if status == "NORMAL":
                if previous_status in (
                    "WARNING", "CRITICAL"
                ):
                    speech.submit(
                        "System has returned to normal. "
                        "No active anomalies detected.",
                        priority=1
                    )

                elif previous_status == "UNKNOWN":
                    speech.submit(
                        "Live monitoring has been restored. "
                        "System status is normal.",
                        priority=1
                    )

            previous_alerts = current_alerts
            previous_status = status

            # Read completed dashboard refresh
            snapshot = read_displayed_briefing()

            if snapshot is not None:
                displayed_at = snapshot.get("displayed_at")

                if (
                    displayed_at
                    and displayed_at != last_displayed_at
                ):
                    last_displayed_at = displayed_at

                    displayed = snapshot.get("briefing")

                    if (
                        status == "NORMAL"
                        and isinstance(displayed, dict)
                        and displayed.get("status") == "NORMAL"
                    ):
                        speech.submit(
                            build_dashboard_message(snapshot),
                            priority=0
                        )

            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("Voice assistant stopped.")

    finally:
        listener.stop()
        speech.stop()


if __name__ == "__main__":
    main()
