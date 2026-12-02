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
# FFT bez ulab je celociselna (fixed-point) a psana pro @micropython.viper:
# pocita primo strojovymi instrukcemi s 32bit cisly, bez alokaci pameti.
# Hodnoty se v kazde vrstve FFT deli 2, takze nikdy nepretecou 32 bitu.
#
# Peak hold pro matici dela main.py (a test), tady se pocitaji jen urovne.
import math
from array import array

try:
    from ulab import numpy as np     # FFT v C (firmware s ulab)
except ImportError:
    np = None                        # bez ulab: celociselna FFT nize

try:
    import micropython               # @micropython.viper = strojovy kod
except ImportError:                  # na PC (testy) dekoratory nic nedelaji
    class micropython:
        @staticmethod
        def viper(f):
            return f

    def ptr32(a):
        return a

    def ptr16(a):
        return a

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

WIN_BITS = 14        # okno v Q14 (1.0 = 16384)
TW_BITS = 13         # sin/cos v Q13 (1.0 = 8192)


@micropython.viper
def _prep(samples, re, im, win, rev, n: int, mean: int):
    """Odecist prumer, okno, ulozit v poradi bit-reverse. |x| <= 16384."""
    pr = ptr32(re)
    pi = ptr32(im)
    pw = ptr32(win)
    pv = ptr16(rev)
    for i in range(n):
        x = (int(samples[i]) - mean) >> 1
        j = pv[i]
        pr[j] = (x * pw[i]) >> 14
        pi[j] = 0


@micropython.viper
def _fft(re, im, cos_t, sin_t, n: int):
    """Radix-2 FFT na miste, kazda vrstva deleno 2 -> vysledek = X / n."""
    pr = ptr32(re)
    pi = ptr32(im)
    pc = ptr32(cos_t)
    ps = ptr32(sin_t)
    size = 2
    step = n >> 1
    while size <= n:
        half = size >> 1
        start = 0
        while start < n:
            k = 0
            a = start
            end = start + half
            while a < end:
                b = a + half
                wr = pc[k]
                wi = ps[k]
                br = pr[b]
                bi = pi[b]
                tr = (wr * br - wi * bi) >> 13
                ti = (wr * bi + wi * br) >> 13
                ar = pr[a]
                ai = pi[a]
                pr[b] = (ar - tr) >> 1
                pi[b] = (ai - ti) >> 1
                pr[a] = (ar + tr) >> 1
                pi[a] = (ai + ti) >> 1
                k += step
                a += 1
            start += size
        size <<= 1
        step >>= 1


@micropython.viper
def _power(re, im, p, top: int):
    """p[k] = re^2 + im^2 pro k < top (vyssi biny nepotrebujeme)."""
    pr = ptr32(re)
    pi = ptr32(im)
    pp = ptr32(p)
    for k in range(top):
        r = pr[k]
        i = pi[k]
        pp[k] = r * r + i * i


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
        top = self.ranges[-1][1]

        # Hannovo okno; meritko: sinus s amplitudou 32768 -> 0 dB
        w2 = 0.0
        win = array("i", bytes(4 * n))
        for i in range(n):
            w = 0.5 - 0.5 * math.cos(2 * math.pi * i / n)
            w2 += w * w
            win[i] = int(w * (1 << WIN_BITS) + 0.5)
        self.scale = 4 / (n * w2) / (32768 * 32768)
        self.levels = [float(db_min)] * len(CENTERS)
        self.last = ticks_ms()

        if np is not None:
            self.win = np.array([v / (1 << WIN_BITS) for v in win])
            return

        # vstup se deli 2 (_prep) a FFT deli n -> X = Y * 2n
        self.scale_int = self.scale * (2 * n) * (2 * n)
        self.win = win
        bits = 0                             # n = 2**bits (bez bit_length,
        while (1 << bits) < n:               # MicroPython ho nema)
            bits += 1
        self.rev = array("H", bytes(2 * n))
        for i in range(n):                   # obracene poradi bitu indexu
            r = 0
            v = i
            for _ in range(bits):
                r = (r << 1) | (v & 1)
                v >>= 1
            self.rev[i] = r
        half = n // 2
        one = 1 << TW_BITS
        self.cos_t = array("i", bytes(4 * half))
        self.sin_t = array("i", bytes(4 * half))
        for k in range(half):                # e^(-j 2 pi k / n)
            self.cos_t[k] = int(round(math.cos(2 * math.pi * k / n) * one))
            self.sin_t[k] = int(round(-math.sin(2 * math.pi * k / n) * one))
        # pracovni buffery, pouzivaji se znovu v kazdem bloku
        self.re = array("i", bytes(4 * n))
        self.im = array("i", bytes(4 * n))
        self.p = array("i", bytes(4 * top))

    def _band_db(self, samples):
        """Neorezane urovne 8 pasem v dB."""
        out = []
        if np is not None:
            x = np.array(samples, dtype=np.float)
            x = (x - np.mean(x)) * self.win
            r = np.fft.fft(x)
            if isinstance(r, tuple):         # ulab bez komplexnich cisel
                re, im = r
            else:                            # ulab s komplexnimi cisly
                re, im = np.real(r), np.imag(r)
            p = re * re + im * im
            for k0, k1 in self.ranges:
                s = float(np.sum(p[k0:k1]))
                out.append(10 * math.log10(self.scale * s + 1e-12) + self.offset)
            return out
        n = self.n
        _prep(samples, self.re, self.im, self.win, self.rev, n, sum(samples) // n)
        _fft(self.re, self.im, self.cos_t, self.sin_t, n)
        p = self.p
        _power(self.re, self.im, p, len(p))
        for k0, k1 in self.ranges:
            s = 0
            for k in range(k0, k1):
                s += p[k]
            out.append(10 * math.log10(self.scale_int * s + 1e-12) + self.offset)
        return out

    def bands(self, samples):
        """Vrati 8 urovni v dB (cela cisla db_min..db_max), 63 Hz ... 8 kHz."""
        raw = self._band_db(samples)
        now = ticks_ms()
        fall = self.release * ticks_diff(now, self.last) / 1000
        self.last = now

        out = []
        for i in range(len(raw)):
            old = self.levels[i]
            new = raw[i] if raw[i] > old else max(raw[i], old - fall)
            new = max(self.db_min, min(self.db_max, new))
            self.levels[i] = new
            out.append(int(round(new)))
        return out

    def raw_bands(self, samples):
        """Urovne v dB bez vyhlazeni a bez orezu (pro mereni a testy)."""
        return self._band_db(samples)

    def reset(self):
        """Vynulovat vyhlazene urovne (napr. po prepnuti rezimu)."""
        self.levels = [float(self.db_min)] * len(CENTERS)
