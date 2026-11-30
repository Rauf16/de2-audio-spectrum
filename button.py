# button.py – tlacitko: kratky stisk = dalsi rezim, dlouhy stisk = reset
from machine import Pin
import time

SHORT = 1
LONG = 2


class Button:
    def __init__(self, pin=14, debounce_ms=50, long_ms=1000):
        # tlacitko proti GND, interni pull-up -> stisk = 0
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self.long_ms = long_ms
        self.raw = 1             # posledni prectena hodnota
        self.stable = 1          # hodnota po odruseni zakmitu
        self.changed_at = time.ticks_ms()
        self.pressed_at = 0
        self.long_done = False

    def poll(self):
        """Volat kazdych ~10 ms. Vrati SHORT, LONG nebo None."""
        now = time.ticks_ms()
        raw = self.pin.value()
        if raw != self.raw:                  # zmena -> zacit merit znovu
            self.raw = raw
            self.changed_at = now

        if raw != self.stable and time.ticks_diff(now, self.changed_at) >= self.debounce_ms:
            self.stable = raw
            if raw == 0:                     # stisk
                self.pressed_at = now
                self.long_done = False
            elif not self.long_done:         # uvolneni pred 1 s
                return SHORT

        if (self.stable == 0 and not self.long_done
                and time.ticks_diff(now, self.pressed_at) >= self.long_ms):
            self.long_done = True            # dlouhy stisk hlasime hned po 1 s
            return LONG
        return None
