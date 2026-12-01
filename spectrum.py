# spectrum.py – Rezim 1 Spektrum: FFT a 8 oktavovych pasem
#
# Postup pro jeden blok vzorku (1024 vzorku pri 40 kHz = 25,6 ms):
#   1. odecist prumer bloku (odstrani DC a klidove napeti 1,65 V)
#   2. Hannovo okno
#   3. FFT -> vykon v kazdem binu, rozliseni 40000/1024 = 39 Hz
#   4. secist biny do 8 oktavovych pasem (63 Hz ... 8 kHz)
#   5. prevod na dBFS: sinus v plnem rozsahu ADC = 0 dB
#   6. rychly nabeh, pomaly pokles (aby sloupce neblikaly)
#
# Peak hold pro matici dela main.py (a test), tady se pocitaji jen urovne.
import math

try:
    from ulab import numpy as np     # FFT v C, rychle (firmware s ulab)
except ImportError:
    np = None                        # bez ulab: FFT v Pythonu (pomalejsi)

try:
    import micropython
    native = micropython.native      # rychlejsi kod na Pico
except ImportError:                  # na PC (testy) dekorator nic nedela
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

CENTERS = (63, 125, 250, 500, 1000, 2000, 4000, 8000)   # stredy pasem v Hz
LABELS = ("63", "125", "250", "500", "1k", "2k", "4k", "8k")


@native
def _fft(re, im, rev, cos_t, sin_t):
    """FFT radix-2 na miste (seznamy re, im). Jen kdyz neni ulab."""
    n = len(re)
    for i in range(n):                       # prehazet podle bit-reverse
        j = rev[i]
        if j > i:
            re[i], re[j] = re[j], re[i]
            im[i], im[j] = im[j], im[i]
    size = 2
    while size <= n:
        half = size // 2
        step = n // size
        for start in range(0, n, size):
            k = 0
            for a in range(start, start + half):
                b = a + half
                wr = cos_t[k]
                wi = sin_t[k]
                tr = wr * re[b] - wi * im[b]
                ti = wr * im[b] + wi * re[b]
                re[b] = re[a] - tr
                im[b] = im[a] - ti
                re[a] += tr
                im[a] += ti
                k += step
        size *= 2


class Spectrum:
    def __init__(self, rate=40000, n=1024, db_min=-40, db_max=0,
                 release=20, offset=0):
        """rate, n   = vzorkovaci frekvence a delka bloku (jako config.py)
        db_min/max  = rozsah zobrazeni (prazdny / plny sloupec)
        release     = rychlost poklesu sloupce v dB/s
        offset      = kalibrace v dB (doladit podle mereni)
        """
        if n & (n - 1):
            raise ValueError("n musi byt mocnina 2")
        self.n = n
        self.db_min = db_min
        self.db_max = db_max
        self.release = release
        self.offset = offset

        # biny pro kazde pasmo: f_stred/sqrt(2) <= k*df < f_stred*sqrt(2)
        df = rate / n
        self.ranges = []
        for fc in CENTERS:
            k0 = max(1, math.ceil(fc / math.sqrt(2) / df))
            k1 = min(n // 2, math.ceil(fc * math.sqrt(2) / df))
            self.ranges.append((k0, max(k1, k0 + 1)))   # aspon 1 bin

        # Hannovo okno a meritko: sinus s amplitudou 32768 -> 0 dB
        w = [0.5 - 0.5 * math.cos(2 * math.pi * i / n) for i in range(n)]
        self.scale = 4 / (n * sum(v * v for v in w)) / (32768 * 32768)

        if np is not None:
            self.win = np.array(w)
        else:
            self.win = w
            bits = n.bit_length() - 1
            self.rev = []
            for i in range(n):               # obracene poradi bitu indexu
                r = 0
                for _ in range(bits):
                    r = (r << 1) | (i & 1)
                    i >>= 1
                self.rev.append(r)
            self.cos_t = [math.cos(2 * math.pi * k / n) for k in range(n // 2)]
            self.sin_t = [-math.sin(2 * math.pi * k / n) for k in range(n // 2)]

        self.levels = [float(db_min)] * len(CENTERS)
        self.last = ticks_ms()

    def _power(self, samples):
        """|X[k]|^2 z bloku vzorku 0-65535."""
        if np is not None:
            x = np.array(samples, dtype=np.float)
            x = (x - np.mean(x)) * self.win
            r = np.fft.fft(x)
            if isinstance(r, tuple):         # ulab bez komplexnich cisel
                re, im = r
            else:                            # ulab s komplexnimi cisly
                re, im = np.real(r), np.imag(r)
            return re * re + im * im
        n = self.n
        mean = sum(samples) / n
        win = self.win
        re = [(samples[i] - mean) * win[i] for i in range(n)]
        im = [0.0] * n
        _fft(re, im, self.rev, self.cos_t, self.sin_t)
        top = self.ranges[-1][1]             # vyssi biny nepotrebujeme
        return [re[k] * re[k] + im[k] * im[k] for k in range(top)]

    def bands(self, samples):
        """Vrati 8 urovni v dB (cela cisla db_min..db_max), 63 Hz ... 8 kHz."""
        p = self._power(samples)
        now = ticks_ms()
        fall = self.release * ticks_diff(now, self.last) / 1000
        self.last = now

        out = []
        for i, (k0, k1) in enumerate(self.ranges):
            s = float(np.sum(p[k0:k1])) if np is not None else sum(p[k0:k1])
            db = 10 * math.log10(self.scale * s + 1e-12) + self.offset
            old = self.levels[i]
            new = db if db > old else max(db, old - fall)   # nabeh / pokles
            new = max(self.db_min, min(self.db_max, new))
            self.levels[i] = new
            out.append(int(round(new)))
        return out

    def raw_bands(self, samples):
        """Urovne v dB bez vyhlazeni a bez orezu (pro mereni a testy)."""
        p = self._power(samples)
        out = []
        for k0, k1 in self.ranges:
            s = float(np.sum(p[k0:k1])) if np is not None else sum(p[k0:k1])
            out.append(10 * math.log10(self.scale * s + 1e-12) + self.offset)
        return out

    def reset(self):
        """Vynulovat vyhlazene urovne (napr. po prepnuti rezimu)."""
        self.levels = [float(self.db_min)] * len(CENTERS)
