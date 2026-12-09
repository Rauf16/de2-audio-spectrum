# button.py – tlacitko:
#   kratky stisk = SHORT, dvojklik = DOUBLE, drzeni 1 s = LONG
#
# Kazdou zmenu na pinu zachyti preruseni (IRQ) i s presnym casem, takze
# nevadi, ze hlavni smycka vola poll() nepravidelne (kresleni OLED trva
# ~30 ms). poll() pak zmeny projde po poradi a vyhodnoti je.
#
# Odruseni zakmitu (debounce):
#   - stisk plati, az je tlacitko sepnute aspon debounce_ms,
#   - uvolneni plati, az je rozepnute aspon release_ms; kratke rozpojeni
#     behem drzeni (zakmity, spatny kontakt v nepajivem poli) se ignoruje.
# Dvojklik: druhy stisk musi zacit do double_ms po uvolneni prvniho.
# Proto se SHORT hlasi az po uplynuti double_ms (jinak by mohl byt dvojklik).
from machine import Pin
from array import array
import time

SHORT = 1
LONG = 2
DOUBLE = 3

_QUEUE = 64                      # kolik zmen pinu se vejde mezi dva poll()


class Button:
    def __init__(self, pin=14, debounce_ms=20, long_ms=1000,
                 release_ms=50, double_ms=350):
        # tlacitko proti GND, interni pull-up -> stisk = 0
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self.release_ms = release_ms
        self.double_ms = double_ms
        self.long_ms = long_ms
        now = time.ticks_ms()
        self.raw = self.pin.value()  # uroven od posledni zmeny
        self.changed_at = now        # kdy se uroven naposledy zmenila
        self.pressed = False         # odruseny stav
        self.pressed_at = now
        self.released_at = now
        self.long_done = False
        self.clicks = 0              # 1 = kratky stisk ceka, jestli prijde druhy
                                     # 2 = prave drzeny druhy stisk dvojkliku
        # tlacitko drzene uz pri startu se nepocita jako stisk
        self.armed = self.raw == 1
        self.events = []

        # fronta zmen plnena z preruseni (bez alokace pameti)
        self.q_t = array("i", [0] * _QUEUE)
        self.q_v = array("b", [0] * _QUEUE)
        self.q_in = 0
        self.q_out = 0
        try:
            self.pin.irq(self._irq, Pin.IRQ_FALLING | Pin.IRQ_RISING, hard=True)
        except (AttributeError, TypeError, ValueError):
            pass                     # bez IRQ (napr. test na PC) -> jen poll()

    def _irq(self, pin):
        i = self.q_in
        if (i + 1) % _QUEUE != self.q_out:   # pri plne fronte zmenu zahodit
            self.q_t[i] = time.ticks_ms()
            self.q_v[i] = pin.value()
            self.q_in = (i + 1) % _QUEUE

    def _advance(self, t):
        """Vyhodnotit casovace az do casu t (uroven se od changed_at nemeni)."""
        steady = time.ticks_diff(t, self.changed_at)
        if not self.pressed:
            if self.raw == 1 and steady >= self.release_ms:
                self.armed = True
            # jeden kratky stisk a druhy neprisel vcas -> SHORT
            if self.clicks == 1 and time.ticks_diff(
                    t, self.released_at) >= self.double_ms:
                if self.raw == 1 or time.ticks_diff(
                        self.changed_at, self.released_at) >= self.double_ms:
                    self.clicks = 0
                    self.events.append(SHORT)
            if self.raw == 0 and self.armed and steady >= self.debounce_ms:
                self.pressed = True
                self.pressed_at = self.changed_at
                self.long_done = False
                if self.clicks == 1:             # druhy stisk vcas
                    self.clicks = 2
        else:
            if self.raw == 1 and steady >= self.release_ms:
                self.pressed = False
                self.released_at = self.changed_at   # skutecny okamzik uvolneni
                if not self.long_done:
                    if self.clicks == 2:
                        self.clicks = 0
                        self.events.append(DOUBLE)
                    else:
                        self.clicks = 1          # mozna prvni stisk dvojkliku
            elif (not self.long_done and time.ticks_diff(
                    t, self.pressed_at) >= self.long_ms):
                self.long_done = True            # dlouhy stisk hned po 1 s
                self.clicks = 0
                self.events.append(LONG)

    def _edge(self, t, v):
        if v != self.raw:
            self._advance(t)                     # stav tesne pred zmenou
            self.raw = v
            self.changed_at = t

    def poll(self):
        """Volat pravidelne (~10 ms). Vrati SHORT, DOUBLE, LONG nebo None."""
        while self.q_out != self.q_in:           # zmeny zachycene prerusenim
            i = self.q_out
            self._edge(self.q_t[i], self.q_v[i])
            self.q_out = (i + 1) % _QUEUE
        now = time.ticks_ms()
        self._edge(now, self.pin.value())        # pojistka, kdyby IRQ chybelo
        self._advance(now)
        return self.events.pop(0) if self.events else None
