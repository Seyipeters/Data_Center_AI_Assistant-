import json
import time
from pathlib import Path
from datetime import datetime, timezone

import board
import busio
import digitalio

from PIL import Image, ImageDraw, ImageFont
from adafruit_epd.uc8179 import Adafruit_UC8179


# Dashboard configuration
WIDTH = 800
HEIGHT = 480

REFRESH_INTERVAL = 180
MAX_DATA_AGE = 30

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)

BRIEFING_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "briefing.json"
)


# Initialise the E-Ink display
def initialise_display():

    spi = busio.SPI(
        board.SCK,
        MOSI=board.MOSI,
        MISO=board.MISO
    )

    ecs = digitalio.DigitalInOut(board.CE0)
    dc = digitalio.DigitalInOut(board.D22)
    rst = digitalio.DigitalInOut(board.D27)
    busy = digitalio.DigitalInOut(board.D17)

    display = Adafruit_UC8179(
        WIDTH,
        HEIGHT,
        spi,
        cs_pin=ecs,
        dc_pin=dc,
        sramcs_pin=None,
        rst_pin=rst,
        busy_pin=busy,
        tri_color=True
    )

    return display


# Read and validate the system briefing
def read_briefing():

    try:
        with BRIEFING_PATH.open("r", encoding="utf-8") as file:
            briefing = json.load(file)

        current_time = datetime.now(timezone.utc)

        generated_at = datetime.fromisoformat(
            briefing["generated_at"]
        )

        age = (current_time - generated_at).total_seconds()

        if age > MAX_DATA_AGE or age < 0:
            print("WARNING: Briefing timestamp is invalid or outdated.")
            return None

        if not briefing.get("data_fresh"):
            print("WARNING: Monitoring data is not fresh.")
            return None

        reading_time = datetime.fromisoformat(
            briefing["reading_timestamp"]
        )

        reading_age = (current_time - reading_time).total_seconds()

        if reading_age > MAX_DATA_AGE or reading_age < 0:
            print("WARNING: Simulator readings are outdated or invalid.")
            return None

        return briefing

    except Exception as error:
        print("BRIEFING ERROR:", error)
        return None



# Configure dashboard fonts
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD_FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

TITLE_FONT = ImageFont.truetype(BOLD_FONT_PATH, 30)
STATUS_FONT = ImageFont.truetype(BOLD_FONT_PATH, 42)
HEADING_FONT = ImageFont.truetype(BOLD_FONT_PATH, 22)
BODY_FONT = ImageFont.truetype(FONT_PATH, 20)
SMALL_FONT = ImageFont.truetype(FONT_PATH, 16)


# Draw the dashboard header
def draw_header(draw, briefing):

    status = briefing["status"] if briefing else "UNKNOWN"

    status_color = BLACK if status == "NORMAL" else RED

    draw.text(
        (20, 15),
        "DATA CENTER AI ASSISTANT",
        font=TITLE_FONT,
        fill=BLACK
    )

    draw.line(
        (20, 60, 780, 60),
        fill=BLACK,
        width=3
    )

    draw.text(
        (20, 75),
        "SYSTEM STATUS",
        font=SMALL_FONT,
        fill=BLACK
    )

    draw.text(
        (20, 100),
        status,
        font=STATUS_FONT,
        fill=status_color
    )



# Draw environmental readings
def draw_environment(draw, briefing):

    environment = briefing["environment"] if briefing else {}

    temperature = environment.get("temperature_c")
    humidity = environment.get("humidity_percent")

    temperature_color = BLACK
    humidity_color = BLACK

    if temperature is not None:
        temperature_text = f"{temperature:.1f}°C"

        if temperature < 18 or temperature > 27:
            temperature_color = RED
    else:
        temperature_text = "--"

    if humidity is not None:
        humidity_text = f"{humidity:.1f}%"

        if humidity < 30 or humidity > 60:
            humidity_color = RED
    else:
        humidity_text = "--"

    draw.text(
        (350, 75),
        "ROOM TEMPERATURE",
        font=SMALL_FONT,
        fill=BLACK
    )

    draw.text(
        (350, 100),
        temperature_text,
        font=STATUS_FONT,
        fill=temperature_color
    )

    draw.text(
        (610, 75),
        "HUMIDITY",
        font=SMALL_FONT,
        fill=BLACK
    )

    draw.text(
        (610, 100),
        humidity_text,
        font=STATUS_FONT,
        fill=humidity_color
    )

    draw.line(
        (20, 160, 780, 160),
        fill=BLACK,
        width=2
    )


# Draw individual server cards
def draw_servers(draw, briefing):

    servers = briefing.get("servers", {}) if briefing else {}

    for index in range(3):

        server_name = f"server_{index + 1:02d}"
        server = servers.get(server_name, {})

        x = 20 + index * 258
        y = 180

        cpu = server.get("cpu_usage_percent")
        memory = server.get("memory_usage_percent")
        cpu_temp = server.get("cpu_temperature_c")

        storage = server.get("storage", {})
        disk = storage.get("disk_usage_percent")

        # Draw card border
        draw.rectangle(
            (x, y, x + 244, y + 185),
            outline=BLACK,
            width=2
        )

        # Draw server name
        draw.text(
            (x + 12, y + 10),
            f"SERVER {index + 1:02d}",
            font=HEADING_FONT,
            fill=BLACK
        )

        draw.line(
            (x + 12, y + 42, x + 232, y + 42),
            fill=BLACK,
            width=1
        )

        metrics = [
            ("CPU", cpu, "%", 90),
            ("Memory", memory, "%", 90),
            ("Disk", disk, "%", 80),
            ("CPU temp", cpu_temp, "°C", 80)
        ]

        for row, (label, value, unit, threshold) in enumerate(metrics):

            color = BLACK

            if value is None:
                value_text = "--"
            else:
                value_text = f"{value:.1f}{unit}"

                if value >= threshold:
                    color = RED

            draw.text(
                (x + 12, y + 53 + row * 30),
                f"{label}: {value_text}",
                font=BODY_FONT,
                fill=color
            )



# Shorten text to fit the display
def fit_text(draw, text, font, max_width):

    if draw.textlength(text, font=font) <= max_width:
        return text

    while text and draw.textlength(
        text + "...", font=font
    ) > max_width:
        text = text[:-1]

    return text + "..."


# Draw alerts and recommended action
def draw_alerts(draw, briefing):

    if briefing:
        alerts = briefing.get("alerts", [])
        action = briefing.get("recommended_action", "")

        if alerts:
            alert_text = f"ALERTS ({len(alerts)}): {alerts[0]}"
            alert_color = RED
        else:
            alert_text = "ALERTS (0): No active alerts"
            alert_color = BLACK

        timestamp = datetime.fromisoformat(
            briefing["reading_timestamp"]
        ).astimezone(timezone.utc)

        reading_text = timestamp.strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )

    else:
        alert_text = "ALERTS: Current system health unknown"
        alert_color = RED
        action = "Check simulator, network and monitoring engine."
        reading_text = "Unavailable"

    draw.text(
        (20, 380),
        fit_text(draw, alert_text, BODY_FONT, 760),
        font=BODY_FONT,
        fill=alert_color
    )

    draw.text(
        (20, 410),
        fit_text(draw, "Action: " + action, SMALL_FONT, 760),
        font=SMALL_FONT,
        fill=BLACK
    )

    draw.line(
        (20, 440, 780, 440),
        fill=BLACK,
        width=1
    )

    draw.text(
        (20, 451),
        "Reading: " + reading_text,
        font=SMALL_FONT,
        fill=BLACK
    )

    draw.text(
        (780, 451),
        "SIMULATED | SNAPSHOT",
        font=SMALL_FONT,
        fill=BLACK,
        anchor="ra"
    )



# Render the complete dashboard
def render_dashboard(briefing):

    image = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        WHITE
    )

    draw = ImageDraw.Draw(image)

    draw_header(draw, briefing)
    draw_environment(draw, briefing)
    draw_servers(draw, briefing)
    draw_alerts(draw, briefing)

    return image


# Main dashboard program

def save_displayed_briefing(briefing):
    snapshot = {
        "displayed_at": datetime.now(timezone.utc).isoformat(),
        "briefing": briefing
    }

    file_path = BRIEFING_PATH.parent / "displayed_briefing.json"
    temp_path = file_path.with_suffix(".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(snapshot, file, indent=4)

    temp_path.replace(file_path)


def main():
    print("Initialising E-Ink display...")
    display = initialise_display()

    try:
        print("Waiting for fresh monitoring data...")

        deadline = time.monotonic() + 30
        briefing = read_briefing()

        while briefing is None and time.monotonic() < deadline:
            time.sleep(2)
            briefing = read_briefing()

        while True:
            print("Rendering dashboard...")
            image = render_dashboard(briefing)

            print("Updating E-Ink display...")
            display.image(image)
            display.display()

            save_displayed_briefing(briefing)
            print("Dashboard update completed.")

            if briefing is None:
                print("UNKNOWN status. Checking for recovery every 5 seconds.")

                while briefing is None:
                    time.sleep(5)
                    briefing = read_briefing()

                print("Fresh monitoring data restored.")

            else:
                print(f"Next refresh in {REFRESH_INTERVAL} seconds.")
                time.sleep(REFRESH_INTERVAL)
                briefing = read_briefing()

    except KeyboardInterrupt:
        print("Dashboard monitoring stopped.")


if __name__ == "__main__":
    main()
