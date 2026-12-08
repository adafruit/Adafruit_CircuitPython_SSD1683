# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
#
# SPDX-License-Identifier: Unlicense

"""Play a GIF on the 4.2" 400x300 monochrome display with fast updates.

Needs CircuitPython with fast e-paper support and the videogif module, such as on the
Feather RP2040 ThinkInk. Copy ssd1683_teapot.gif to CIRCUITPY.

Fast updates exceed panel makers' refresh limits, and long-term wear on the panel is unknown.
"""

import board
import busio
import displayio
import videocore
import videogif
from fourwire import FourWire

import adafruit_ssd1683

displayio.release_displays()

spi = busio.SPI(board.EPD_SCK, MOSI=board.EPD_MOSI, MISO=None)
display_bus = FourWire(
    spi,
    command=board.EPD_DC,
    chip_select=board.EPD_CS,
    reset=board.EPD_RESET,
    baudrate=20_000_000,
)

# lag_frames turns on fast updates. Each change is driven for 4 refreshes: more gives darker
# motion with more smear and uses more memory.
display = adafruit_ssd1683.SSD1683(
    display_bus, width=400, height=300, busy_pin=board.EPD_BUSY, lag_frames=4
)

gif = videogif.GifDecoder("/ssd1683_teapot.gif")
# 1 bit per pixel, each row padded to a whole byte
video = videocore.VideoBuffer(
    bytearray((gif.width + 7) // 8 * gif.height), colorspace=displayio.Colorspace.L1
)
root = displayio.Group()
root.append(video)
display.root_group = root
video.play(gif)

# The GIF decodes in the background. Refresh as soon as the last update finishes.
while True:
    if not display.busy:
        display.refresh()
