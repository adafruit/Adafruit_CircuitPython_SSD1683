# SPDX-FileCopyrightText: 2017 Scott Shawcroft, written for Adafruit Industries
# SPDX-FileCopyrightText: Copyright (c) 2025 Scott Shawcroft for Adafruit Industries
#
# SPDX-License-Identifier: MIT
"""
`adafruit_ssd1683`
================================================================================

CircuitPython `displayio` driver for SSD1683-based ePaper displays


* Author(s): Scott Shawcroft

Implementation Notes
--------------------

**Software and Dependencies:**

* Adafruit CircuitPython firmware for the supported boards:
  https://github.com/adafruit/circuitpython/releases

"""

from epaperdisplay import EPaperDisplay

try:
    import typing

    from fourwire import FourWire
except ImportError:
    pass


__version__ = "0.0.0+auto.0"
__repo__ = "https://github.com/adafruit/Adafruit_CircuitPython_SSD1683.git"

_START_SEQUENCE = (
    b"\x12\x80\x00\x32"  # soft reset and wait 50ms
    b"\x21\x00\x02\x40\x00"  # Display update control 1 & 2
    b"\x3c\x00\x01\x05"  # border waveform control
    b"\x11\x00\x01\x03"  # Ram data entry mode
    b"\x18\x00\x01\x80"  # temp control
    b"\x01\x00\x03\x00\x00\x00"  # driver output control
)

_DISPLAY_UPDATE_MODE = b"\x22\x00\x01\xf7"  # display update mode

_STOP_SEQUENCE = b"\x10\x80\x01\x01\x64"  # Deep Sleep

# Fast updates (lag_frames > 0) for the 400x300 panel. The LUT from _fast_lut() goes between
# these two parts.
_FAST_START_SEQUENCE = (
    b"\x12\x80\x00\x32"  # soft reset and wait 50ms
    b"\x18\x00\x01\x80"  # temp control
    b"\x11\x00\x01\x03"  # Ram data entry mode
    b"\x01\x00\x03\x2b\x01\x00"  # driver output control, 300 gates
)
_FAST_START_SEQUENCE_END = (
    b"\x3f\x00\x01\x07"  # end option
    b"\x03\x00\x01\x17"  # gate driving voltage
    b"\x04\x00\x03\x41\xa8\x32"  # source driving voltage
    b"\x2c\x00\x01\x30"  # VCOM
    b"\x21\x00\x02\x00\x00"  # Display update control 1, both RAMs normal
    b"\x3c\x00\x01\x80"  # border waveform control, VCOM
    b"\x37\x00\x0a\x00\xff\xff\xff\x00\x00\x00\x00\x00\x00"  # display option, no ping-pong
    b"\x22\x00\x01\xc0\x20\x00\x00"  # clock and analog on
)

# Full refresh with the waveform stored in the panel, run when both RAMs are white.
_FAST_CLEAN_SEQUENCE = (
    b"\x12\x80\x00\x32"  # soft reset and wait 50ms
    b"\x3c\x00\x01\x05"  # border waveform control
    b"\x18\x00\x01\x80"  # temp control
    b"\x11\x00\x01\x03"  # Ram data entry mode
    b"\x44\x00\x02\x00\x31"  # full column window
    b"\x45\x00\x04\x00\x00\x2b\x01"  # full row window
    b"\x01\x00\x03\x2b\x01\x00"  # driver output control, 300 gates
    b"\x1a\x00\x02\x5a\x00"  # temperature register
    b"\x22\x00\x01\x91\x20\x00\x00"  # load the stored waveform
    b"\x22\x00\x01\xc7\x20\x00\x00"  # full refresh
)

# Full RAM window, then a refresh with the loaded LUT.
_FAST_REFRESH_SEQUENCE = (
    b"\x44\x00\x02\x00\x31"  # full column window
    b"\x45\x00\x04\x00\x00\x2b\x01"  # full row window
    b"\x22\x00\x01\x0c"  # display with the loaded LUT
    b"\x20\x00\x00"  # master activation
)


def _fast_lut() -> bytearray:
    # One 8 ms frame (125 Hz) per refresh. A pixel is driven one step toward its black RAM value
    # when the two RAMs differ and not driven when they match.
    lut = bytearray(227)
    # LUTC, WW, BW (VSH1), WB (VSL), BB
    for i, voltage in enumerate((0x00, 0x00, 0x40, 0x80, 0x00)):
        lut[i * 42 : i * 42 + 7] = bytes((1, voltage | 1, 0, 0, 0, 1, 0))
    lut[224] = 0x05  # frame rate
    return lut


# pylint: disable=too-few-public-methods
class SSD1683(EPaperDisplay):
    r"""SSD1683 driver

    :param bus: The data bus the display is on
    :param \**kwargs:
        See below

    :Keyword Arguments:
        * *width* (``int``) --
          Display width
        * *height* (``int``) --
          Display height
        * *rotation* (``int``) --
          Display rotation
        * *lag_frames* (``int``) --
          0, the default, for normal updates. 1 to 32 turns on fast updates for animation on
          the 400x300 monochrome panel, see `epaperdisplay.EPaperDisplay`. Needs a ``busy_pin``,
          a reset pin and firmware with fast e-paper support. Can't be used with ``custom_lut``.
          Fast updates exceed panel makers' refresh limits, and long-term wear is unknown.
    """

    def __init__(
        self, bus: FourWire, custom_lut: bytes = b"", lag_frames: int = 0, **kwargs
    ) -> None:
        stop_sequence = bytearray(_STOP_SEQUENCE)
        try:
            bus.reset()
        except RuntimeError:
            # No reset pin defined, so no deep sleeping
            stop_sequence = b""

        if lag_frames:
            if custom_lut:
                raise ValueError("custom_lut can't be used with lag_frames")
            kwargs.setdefault("seconds_per_frame", 0)
            super().__init__(
                bus,
                _FAST_START_SEQUENCE + b"\x32\x00\xe3" + _fast_lut() + _FAST_START_SEQUENCE_END,
                stop_sequence,
                **kwargs,
                colstart=0,
                ram_width=400 // 8,
                ram_height=300,
                busy_state=True,
                write_black_ram_command=0x24,
                write_previous_ram_command=0x26,
                lag_frames=lag_frames,
                clean_sequence=_FAST_CLEAN_SEQUENCE,
                set_column_window_command=0x44,
                set_row_window_command=0x45,
                set_current_column_command=0x4E,
                set_current_row_command=0x4F,
                refresh_display_command=_FAST_REFRESH_SEQUENCE,
                always_toggle_chip_select=False,
                address_little_endian=True,
                two_byte_sequence_length=True,
            )
            return

        load_lut = b""
        display_update_mode = bytearray(_DISPLAY_UPDATE_MODE)
        if custom_lut:
            load_lut = b"\x32" + len(custom_lut).to_bytes(2) + custom_lut
            display_update_mode[-1] = 0xC7

        start_sequence = bytearray(_START_SEQUENCE + load_lut + display_update_mode)

        width = kwargs["width"]
        height = kwargs["height"]
        if "rotation" in kwargs and kwargs["rotation"] % 180 != 90:
            width, height = height, width

        if "highlight_color" in kwargs or "grayscale" in kwargs:
            # Enable color RAM
            start_sequence[7] = 0
        if "highlight_color" in kwargs:
            # Switch refresh mode
            display_update_mode[-1] = 0xF7
        start_sequence[len(_START_SEQUENCE) - 3] = (width - 1) & 0xFF
        start_sequence[len(_START_SEQUENCE) - 2] = ((width - 1) >> 8) & 0xFF

        super().__init__(
            bus,
            start_sequence,
            stop_sequence,
            **kwargs,
            colstart=0,
            # Although the docs say ram_width is in pixels, it determines the wrong
            # number of bytes in the address. So, provide number of bytes.
            ram_width=400 // 8,
            ram_height=300,
            busy_state=True,
            write_black_ram_command=0x24,
            write_color_ram_command=0x26,
            set_column_window_command=0x44,
            set_row_window_command=0x45,
            set_current_column_command=0x4E,
            set_current_row_command=0x4F,
            refresh_display_command=0x20,
            always_toggle_chip_select=False,
            address_little_endian=True,
            two_byte_sequence_length=True,
        )
