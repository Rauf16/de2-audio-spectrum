# button.py – tlacitko: kratky stisk = dalsi rezim, dlouhy stisk = reset
#
# Odruseni zakmitu (debounce):
#   - stisk plati, az je tlacitko sepnute aspon debounce_ms,
#   - uvolneni plati, az je rozepnute aspon release_ms; kratke rozpojeni
#     behem drzeni (zakmity, spatny kontakt v nepajivem poli) se ignoruje,
#   - dalsi stisk se prijme nejdriv gap_ms po uvolneni (zakmity pri
#     pousteni uz nevyrobi dalsi stisk).
from machine import Pin
import time

SHORT = 1
LONG = 2


class Button:
    def __init__(self, pin=14, debounce_ms=20, long_ms=1000,
                 release_ms=100, gap_ms=200):
        # tlacitko proti GND, interni pull-up -> stisk = 0
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self.release_ms = release_ms
        self.gap_ms = gap_ms
        self.long_ms = long_ms
        now = time.ticks_ms()
        self.raw = self.pin.value()  # posledni prectena hodnota
        self.changed_at = now        # kdy se raw naposledy zmenila
        self.pressed = False         # odruseny stav
        self.pressed_at = now
        self.released_at = now
        self.long_done = False
        # tlacitko drzene uz pri startu se nepocita jako stisk
        self.armed = self.raw == 1

    def poll(self):
        """Volat pravidelne (~10 ms). Vrati SHORT, LONG nebo None."""
        now = time.ticks_ms()
        raw = self.pin.value()
        if raw != self.raw:                  # zmena -> zacit merit znovu
            self.raw = raw
            self.changed_at = now
        steady = time.ticks_diff(now, self.changed_at)

        if not self.pressed:
            if raw == 1 and steady >= self.release_ms:
                self.armed = True
            if (raw == 0 and self.armed and steady >= self.debounce_ms
                    and time.ticks_diff(now, self.released_at) >= self.gap_ms):
                self.pressed = True
                self.pressed_at = self.changed_at
                self.long_done = False
            return None

        # tlacitko je drzene
        if raw == 1 and steady >= self.release_ms:
            self.pressed = False
            self.released_at = self.changed_at   # skutecny okamzik uvolneni
            if not self.long_done:
                return SHORT
            return None
        if (not self.long_done
                and time.ticks_diff(now, self.pressed_at) >= self.long_ms):
            self.long_done = True            # dlouhy stisk hlasime hned po 1 s
            return LONG
        return None
