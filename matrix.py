# matrix.py – RGB LED matice 8x8 WS2812B (GP15)
#   bars  – Rezim 1: 8 sloupcu zelena -> zluta -> cervena + tecka peak hold
#   vu    – Rezim 2: VU metr pres celou sirku, pri CLIP blika horni radek
#   tuned – Rezim 3: cela matice zelena (naladeno) / cervena (rozladeno)
import time
from machine import Pin
from neopixel import NeoPixel

VU_DB_MIN = -48       # Rezim 2: prazdna matice (jako OLED)
BLINK_MS = 250        # perioda blikani CLIP


class Matrix:
    def __init__(self, pin=15, bright=20, serpentine=False):
        """bright = jas 0-255 (64 LED na plny jas = az 3,8 A, proto malo).
        serpentine = True, kdyz je kazdy druhy radek LED zapojeny obracene
        (overit testem tests/test_matrix.py).
        """
        self.np = NeoPixel(Pin(pin), 64)
        self.serpentine = serpentine
        b = bright
        self.GREEN = (0, b, 0)
        self.YELLOW = (b, b, 0)
        self.RED = (b, 0, 0)
        self.WHITE = (b, b, b)
        self.OFF = (0, 0, 0)

    def pixel(self, x, y):
        """Sloupec x 0-7 zleva, radek y 0-7 zespodu -> index LED (0 = vlevo nahore)."""
        row = 7 - y
        if self.serpentine and row % 2:
            x = 7 - x
        return row * 8 + x

    def row_color(self, y):
        """Spodni 4 radky zelene, 2 zlute, horni 2 cervene."""
        if y < 4:
            return self.GREEN
        if y < 6:
            return self.YELLOW
        return self.RED

    # ---------- Rezim 1: Spektrum ----------
    def bars(self, heights, peaks):
        """heights, peaks = 8 cisel 0-8 (vyska sloupce a peak hold)."""
        np = self.np
        np.fill(self.OFF)
        for x in range(8):
            h = max(0, min(8, int(heights[x])))
            for y in range(h):
                np[self.pixel(x, y)] = self.row_color(y)
            p = max(0, min(8, int(peaks[x])))
            if p > h:                        # tecka peak hold nad sloupcem
                np[self.pixel(x, p - 1)] = self.WHITE
        np.write()

    # ---------- Rezim 2: Hlasitost ----------
    def vu(self, level_db, clip):
        """level_db = RMS v dBFS; vyska 0-8 radku pres celou sirku."""
        level_db = max(VU_DB_MIN, min(0, level_db))
        h = int((level_db - VU_DB_MIN) * 8 / -VU_DB_MIN)
        np = self.np
        np.fill(self.OFF)
        for y in range(h):
            c = self.row_color(y)
            for x in range(8):
                np[self.pixel(x, y)] = c
        if clip:                             # horni radek blika cervene
            c = self.RED if (time.ticks_ms() // BLINK_MS) % 2 == 0 else self.OFF
            for x in range(8):
                np[self.pixel(x, 7)] = c
        np.write()

    # ---------- Rezim 3: Ladicka ----------
    def tuned(self, ok):
        self.np.fill(self.GREEN if ok else self.RED)
        self.np.write()

    def clear(self):
        self.np.fill(self.OFF)
        self.np.write()
