# Data Center AI Assistant

A proactive desk assistant that helps server operators
monitor data center conditions without needing to perform
routine manual checks in the server room....

The prototype combines simulated server data, cloud
communication, automated anomaly detection, an E-Ink
dashboard and an interactive voice assistant.

The complete system operates independently on a Raspberry
Pi 5 after initial installation and configuration.

## 1. Key Features

- Continuous monitoring of three simulated servers.
- Firebase Realtime Database integration.
- Automatic anomaly detection.
- Structured system health briefings.
- E-Ink dashboard with normal, warning, critical and
  unknown system states.
- Automatic spoken dashboard announcements.
- Proactive warning and critical alerts.
- Automatic recovery announcements.
- Interactive voice questions.
- STOP, MUTE, UNMUTE and RESUME voice controls.
- Automatic startup after reboot.
- Continuous presentation demonstration mode.

## 2. System Architecture

```text
Python Data Simulator
        |
        v
Firebase Realtime Database
        |
        v
Raspberry Pi Monitoring Engine
        |
        v
Structured System Briefing (JSON)
        |
        +---------------------+
        |                     |
        v                     v
E-Ink Dashboard        Voice Assistant
        |                     |
        v                     v
Visual Information     Spoken Information
```

The monitoring engine uses deterministic threshold-based
anomaly detection. Whisper provides local AI-based speech
recognition, while Piper provides neural text-to-speech.

The prototype does not require an external LLM API.

## 3. Hardware Requirements

- Raspberry Pi 5
- Raspberry Pi power supply
- Active cooling
- MicroSD card with Raspberry Pi OS
- Adafruit E-Ink Bonnet (6418)
- 7.5-inch 800 x 480 tri-color E-Ink display (6415)
- USB microphone
- USB speaker
- Internet connection

All server and environmental readings are simulated.
Physical environmental sensors are not required.

## 4. Software Requirements

- Raspberry Pi OS
- Python 3
- Firebase Admin SDK
- Adafruit Blinka
- Adafruit CircuitPython EPD
- Pillow
- Piper text-to-speech
- Whisper.cpp speech recognition
- ALSA audio utilities
- eSpeak NG
- systemd

## 5. Repository Structure

| File | Purpose |
| --- | --- |
| main.py | Data simulator and demonstration mode |
| monitor.py | Monitoring and anomaly detection |
| briefing.py | Structured system briefing |
| display.py | E-Ink dashboard |
| voice_assistant.py | Speech output and alert priorities |
| voice_input.py | Speech recognition and voice controls |
| requirements.txt | Core Python dependencies |
| requirements-display.txt | Display dependencies |
| requirements-voice.txt | Voice dependencies |
| systemd/ | Automatic startup configurations |
| data/ | Locally generated runtime data |

Runtime data, credentials and AI models are excluded
from Git tracking.

## 6. Raspberry Pi Installation

Install the required system packages:

```bash
sudo apt update
sudo apt install -y git python3-pip python3-venv \
    build-essential cmake alsa-utils espeak-ng \
    fonts-dejavu-core
```

Clone the repository:

```bash
cd ~
git clone https://github.com/Seyipeters/Data_Center_AI_Assistant-.git
cd Data_Center_AI_Assistant-
```

Create the Python virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-display.txt
python -m pip install -r requirements-voice.txt

python -m pip check
```

Enable SPI using:

```bash
sudo raspi-config
```

Select Interface Options, enable SPI and reboot if required.

Connect the display hardware with the Raspberry Pi powered
off and disconnected from its power supply.

## 7. Firebase Configuration

Create a Firebase Realtime Database and obtain an authorized
service account credential.

Store the credential securely outside the repository:

```bash
mkdir -p ~/.firebase
chmod 700 ~/.firebase
```

Place the service account JSON at:

```text
/home/pi/.firebase/service-account.json
```

Restrict access:

```bash
chmod 600 ~/.firebase/service-account.json
```

Configure the environment variables for manual operation:

```bash
export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.firebase/service-account.json"
export FIREBASE_DATABASE_URL="YOUR_FIREBASE_DATABASE_URL"
```

Replace YOUR_FIREBASE_DATABASE_URL with the actual database URL.

Firebase database structure:

```text
/current
/history/{push-id}
```

The simulator also saves readings locally in:

```text
data/current.json
data/history.jsonl
```

Never commit service account credentials to GitHub.
Public database access is not required for the authorized
Firebase Admin SDK connection.

## 8. Voice Assistant Installation

### Whisper speech recognition

```bash
cd ~
git clone --depth 1 https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp

cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release -j 4

bash ./models/download-ggml-model.sh base.en
```

Expected model location:

```text
/home/pi/whisper.cpp/models/ggml-base.en.bin
```

### Piper speech synthesis

```bash
mkdir -p ~/piper-voices
cd ~/piper-voices

wget -c https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx

wget -c https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
```

### Audio devices

Identify the microphone and speaker:

```bash
arecord -l
aplay -l
```

The prototype uses:

```text
Microphone: plughw:CARD=Device,DEV=0
Speaker:    plughw:CARD=UACDemoV10,DEV=0
```

Adjust MIC_DEVICE in voice_input.py and SPEAKER_DEVICE
in voice_assistant.py if different hardware is used.

Adjust speaker volume using:

```bash
alsamixer
sudo alsactl store
```

## 9. Monitoring Parameters

The system monitors:

### Server room

- Temperature
- Humidity
- Smoke detection
- Fire detection
- Power status

### Individual servers

- CPU usage
- Memory usage
- CPU temperature
- Disk usage
- Disk temperature
- Disk health
- Network latency

### Prototype anomaly thresholds

| Parameter | Warning | Critical |
| --- | --- | --- |
| Room temperature | Below 18 or above 27 C | Below 10 or above 32 C |
| Humidity | Below 30 or above 60 percent | Not configured |
| CPU usage | 90 percent or higher | Not configured |
| Memory usage | 90 percent or higher | Not configured |
| CPU temperature | 80 C or higher | 90 C or higher |
| Disk usage | 80 percent or higher | 95 percent or higher |
| Disk temperature | 50 C or higher | Not configured |
| Network latency | 100 ms or higher | Not configured |
| Disk health | - | Not healthy |
| Smoke, fire or power outage | - | Detected |

These are configurable prototype thresholds, not universal
production data center operating limits.

## 10. Simulator Scenarios

Available scenarios:

- normal
- demo
- overheating
- high_server_temperature
- high_humidity
- smoke
- fire
- power_failure
- storage_full
- disk_full
- storage_failure

Normal room temperature defaults to 18-27 C.

For manual testing:

```bash
python main.py --scenario normal --interval 5
```

Generate one full-disk reading:

```bash
python main.py --scenario disk_full --count 1
```

Generate one server overheating reading:

```bash
python main.py --scenario high_server_temperature --count 1
```

Do not run a manual simulator while the automatic simulator
service is writing to the same Firebase database.

## 11. Automatic Demonstration Mode

The presentation mode generates approximately 66.7 percent
normal readings and 33.3 percent abnormal readings.

Each cycle contains:

- Four minutes of normal readings.
- Four minutes of normal readings.
- Four minutes with one simulated anomaly.

The anomaly rotates automatically.

| Approximate time | Condition |
| --- | --- |
| 0-8 minutes | Normal |
| 8-12 minutes | Server 1 high CPU usage |
| 12-20 minutes | Normal |
| 20-24 minutes | Server 2 high memory usage |
| 24-32 minutes | Normal |
| 32-36 minutes | Server 3 CPU overheating |
| 36-44 minutes | Normal |
| 44-48 minutes | Room overheating |
| 48-56 minutes | Normal |
| 56-60 minutes | Server 3 disk full |

The sequence repeats automatically.

The timing assumes a five-second simulator interval.
Firebase upload time may slightly extend each phase.

## 12. E-Ink Dashboard

The dashboard displays:

- Overall system status.
- Room temperature and humidity.
- Three individual server cards.
- CPU, memory and disk usage.
- CPU temperature.
- Active anomaly information.
- Recommended operator action.
- Reading timestamp.

The dashboard waits 180 seconds between completed
refreshes. Actual update cycles also include rendering
and physical display refresh time.

The dashboard represents a periodic snapshot rather than
a continuously refreshed live display.

## 13. Voice Assistant

The assistant automatically announces the displayed
dashboard when the system is normal.

Announcements include room conditions and all three
servers' CPU usage, memory usage, disk usage and CPU
temperature.

Live warnings and critical alerts are processed separately
from the E-Ink refresh cycle.

### Supported voice commands

| Command | Function |
| --- | --- |
| Data Center, system status | Current system health |
| Data Center, dashboard | Full displayed dashboard |
| Data Center, server one | Server 1 metrics |
| Data Center, server two | Server 2 metrics |
| Data Center, server three | Server 3 metrics |
| Data Center, room temperature | Current temperature |
| Data Center, humidity | Current humidity |
| Data Center, active alerts | Current anomalies |
| STOP | Interrupt noncritical speech |
| MUTE | Disable noncritical speech |
| UNMUTE | Enable speech |
| RESUME | Enable speech |

Critical alerts have the highest speech priority and
remain enabled when the assistant is muted.

## 14. Automatic Startup

The systemd configurations assume:

- Raspberry Pi username: pi
- Repository: /home/pi/Data_Center_AI_Assistant-
- Python environment: .venv inside the repository

Adjust these paths if using a different username or
installation directory.

Create the protected environment configuration:

```bash
cd ~/Data_Center_AI_Assistant-

sudo install -d -m 755 /etc/datacenter-ai

sudo install -m 600 systemd/firebase.env.example \
    /etc/datacenter-ai/firebase.env

sudo nano /etc/datacenter-ai/firebase.env
```

Enter the correct Firebase database URL and credential path.

Install the services:

```bash
sudo cp systemd/datacenter-*.service /etc/systemd/system/
sudo cp systemd/datacenter-ai.target /etc/systemd/system/

sudo systemctl daemon-reload
sudo systemctl enable --now datacenter-ai.target
```

The target starts all four services automatically:

- datacenter-simulator
- datacenter-monitor
- datacenter-display
- datacenter-voice

No manually opened terminals are required during operation.

## 15. System Management

Check service status:

```bash
systemctl list-units 'datacenter-*' --all --no-pager
```

Stop the complete system:

```bash
sudo systemctl stop datacenter-ai.target
```

Start the complete system:

```bash
sudo systemctl start datacenter-ai.target
```

Restart the complete system:

```bash
sudo systemctl restart datacenter-ai.target
```

View live voice logs:

```bash
journalctl -u datacenter-voice -f
```

View monitoring logs:

```bash
journalctl -u datacenter-monitor -f
```

## 16. Operational Timing

| Component | Interval |
| --- | --- |
| Simulator | 5 seconds |
| Monitoring engine | 5 seconds |
| Voice monitoring | 2 seconds |
| E-Ink refresh wait | 180 seconds |
| Demonstration phase | Approximately 240 seconds |
| Data freshness limit | 30 seconds |

## 17. Testing and Validation

The following functionality has been demonstrated:

- Firebase data upload and retrieval.
- Normal and abnormal condition detection.
- Structured JSON briefing generation.
- E-Ink dashboard rendering.
- Unknown status when monitoring data becomes stale.
- Automatic dashboard voice announcements.
- Announcements covering all three servers.
- Proactive warning announcements.
- Recovery announcements.
- Local speech recognition.
- Automatic service startup after reboot.

The demonstration simulator was tested with 720 readings:

| Test result | Count |
| --- | --- |
| Normal readings | 480 |
| Abnormal readings | 240 |
| Total readings | 720 |

Each abnormal reading contained exactly one detectable
anomaly. All assertions passed.

## 18. Prototype Limitations

- All monitored readings are simulated.
- The system is not connected to physical production servers.
- Monitoring thresholds are simplified prototype rules.
- The E-Ink dashboard is periodically refreshed.
- Voice recognition may be affected by background noise.
- Voice interruption may be delayed by speech processing.
- Dedicated acoustic echo cancellation is not implemented.
- Mute settings reset when the voice service restarts.
- Firebase communication requires internet connectivity.
- Historical data grows continuously without retention limits.
- Full live demonstration-cycle testing, voice-control
  reliability and long-duration reliability require
  further validation.
- A fresh installation on another Raspberry Pi has not
  yet been independently verified.

## 19. Future Improvements

- Integration with physical sensors and real server metrics.
- Improved acoustic echo cancellation.
- Historical data visualization.
- Configurable data retention.
- Improved anomaly detection.
- Scheduled morning briefings.
- Predictive maintenance capabilities.
- Natural language analysis using an optional LLM.

## 20. Project Status

Functional student engineering prototype.

Designed to demonstrate proactive data center monitoring,
cloud communication, embedded computing, visual information
delivery and AI-assisted voice interaction.
<img width="1600" height="900" alt="Final Prototype" src="https://github.com/user-attachments/assets/b7212923-bcb2-46c9-96a4-13c5c521373c" />
<img width="1600" height="1200" alt="E-Ink Display" src="https://github.com/user-attachments/assets/1aa208e3-1c18-43d2-8233-b2728e0ae30a" />
[AI Voice Assistant (With Voice Command).zip](https://github.com/user-attachments/files/35980258/AI.Voice.Assistant.With.Voice.Command.zip)


