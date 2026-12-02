
import board
import busio
import digitalio

from PIL import Image, ImageDraw, ImageFont
from adafruit_epd.uc8179 import Adafruit_UC8179


print("Initialising E-Ink display...")

# Configure SPI communication
spi = busio.SPI(
    board.SCK,
    MOSI=board.MOSI,
    MISO=board.MISO
)

# Configure bonnet pins
ecs = digitalio.DigitalInOut(board.CE0)
dc = digitalio.DigitalInOut(board.D22)
rst = digitalio.DigitalInOut(board.D27)
busy = digitalio.DigitalInOut(board.D17)

# Initialise the 7.5-inch tri-colour display
display = Adafruit_UC8179(
    800,
    480,
    spi,
    cs_pin=ecs,
    dc_pin=dc,
    sramcs_pin=None,
    rst_pin=rst,
    busy_pin=busy,
    tri_color=True
)

# Define colours
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)

# Create a blank image
width = display.width
height = display.height

image = Image.new("RGB", (width, height), WHITE)
draw = ImageDraw.Draw(image)

# Configure fonts
font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

title_font = ImageFont.truetype(font_path, 40)
status_font = ImageFont.truetype(font_path, 36)
body_font = ImageFont.truetype(font_path, 24)

# Draw border
draw.rectangle(
    (10, 10, width - 11, height - 11),
    outline=BLACK,
    width=4
)

# Draw text
draw.text(
    (width // 2, 80),
    "DATA CENTER",
    font=title_font,
    fill=BLACK,
    anchor="mm"
)

draw.text(
    (width // 2, 140),
    "AI ASSISTANT",
    font=title_font,
    fill=BLACK,
    anchor="mm"
)

draw.line(
    (50, 185, width - 50, 185),
    fill=BLACK,
    width=3
)

draw.text(
    (width // 2, 240),
    "DISPLAY TEST",
    font=status_font,
    fill=RED,
    anchor="mm"
)

draw.text(
    (width // 2, 320),
    "Raspberry Pi 5",
    font=body_font,
    fill=BLACK,
    anchor="mm"
)

draw.text(
    (width // 2, 380),
    "E-Ink display connected",
    font=body_font,
    fill=BLACK,
    anchor="mm"
)

# Send image to the physical display
print("Updating display. Please wait...")

display.image(image)
display.display()

print("Display test completed.")
