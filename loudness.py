# loudness.py – Rezim 2 Hlasitost: RMS, peak a CLIP v dBFS
#
# Meritko stejne jako Rezim 1 (spectrum.py): sinus v plnem rozsahu ADC
# ma RMS 0 dBFS i peak 0 dBFS (RMS se nasobi sqrt(2), konvence AES17).
# Ton, ktery v Rezimu 1 ukaze -12 dB, tady ukaze RMS -12 dBFS.
#
#   1. odecist prumer bloku (DC a klidove napeti 1,65 V, at je jakekoli)
#   2. RMS a nejvetsi odchylka od prumeru (sample peak)
#   3. CLIP = aspon CLIP_COUNT vzorku na hranici ADC; drzi se CLIP_HOLD_MS,
#      aby varovani stihlo bliknout i po kratkem prebuzeni
import math

try:
    import micropython               # @micropython.native = rychlejsi kod
except ImportError:                  # na PC (testy) dekorator nic nedela
    class micropython:
        @staticmethod
        def native(f):
            return f

try:
    from time import ticks_ms, ticks_diff
except ImportError:                  # na PC
    import time as _time

    def ticks_ms():
        return int(_time.time() * 1000)

    def ticks_diff(a, b):
        return a - b

FULL = 32768          # amplituda plneho rozsahu (vzorky 0-65535)
CLIP_HI = 65000       # vzorek nad touto hodnotou = ADC na maximu
CLIP_LO = 65535 - CLIP_HI
CLIP_COUNT = 2        # kolik takovych vzorku v bloku = CLIP (1 = i sum ADC)
CLIP_HOLD_MS = 1000   # jak dlouho po prebuzeni zustane CLIP
DB_FLOOR = -90.0      # vysledek pro uplne ticho


@micropython.native
def _stats(samples, lo, hi):
    """Vrati (soucet ctvercu, nejvetsi odchylka, pocet vzorku na hranici).

    Vzorky jsou 12bit hodnoty z ADC posunute na 16 bitu, takze spodni 4 bity
    nic nenesou. Ctverce se pocitaji ve 12 bitech (x >> 4) a scitaji po 32,
    aby zustaly v malych int (rychle v MicroPythonu, bez alokaci).
    """
    n = len(samples)
    s = 0
    for v in samples:
        s += v
    mean = s // n

    total = 0.0
    part = 0
    count = 0
    peak = 0
    clips = 0
    for v in samples:
        if v >= hi or v <= lo:
            clips += 1
        x = v - mean
        if x < 0:
            x = -x
        if x > peak:
            peak = x
        y = x >> 4
        part += y * y
        count += 1
        if count == 32:
            total += part
            part = 0
            count = 0
    total += part
    return total * 256, peak, clips     # *256 = zpet do 16bit meritka


class Loudness:
    def __init__(self, clip_count=CLIP_COUNT, clip_hold_ms=CLIP_HOLD_MS):
        self.clip_count = clip_count
        self.clip_hold_ms = clip_hold_ms
        self.clip_at = None          # cas posledniho prebuzeni

    def measure(self, samples):
        """Vrati (rms_dbfs, peak_dbfs, clip) pro blok vzorku 0-65535."""
        total, peak, clips = _stats(samples, CLIP_LO, CLIP_HI)
        rms = math.sqrt(total / len(samples)) * math.sqrt(2)
        rms_db = 20 * math.log10(rms / FULL) if rms > 0 else DB_FLOOR
        peak_db = 20 * math.log10(peak / FULL) if peak > 0 else DB_FLOOR

        now = ticks_ms()
        if clips >= self.clip_count:
            self.clip_at = now
        clip = (self.clip_at is not None
                and ticks_diff(now, self.clip_at) < self.clip_hold_ms)
        return max(rms_db, DB_FLOOR), max(peak_db, DB_FLOOR), clip

    def reset(self):
        """Zrusit drzeni CLIP (napr. dlouhym stiskem)."""
        self.clip_at = None
