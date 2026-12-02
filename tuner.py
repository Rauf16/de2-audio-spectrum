# tuner.py – Rezim 3 Ladicka: dominantni frekvence, nota, odchylka v centech
#
# Metoda: YIN (normovana rozdilova funkce). Hleda periodu signalu, takze
# funguje i pro tony s vyssimi harmonickymi (kytara, hlas), kde FFT
# s rozlisenim 40 Hz na ladeni nestaci.
import math
from array import array

try:
    import micropython               # @micropython.viper = strojovy kod
except ImportError:                  # na PC (testy) dekorator nic nedela
    class micropython:
        @staticmethod
        def viper(f):
            return f

    def ptr32(a):
        return a

NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
A4 = 440.0          # ladici ton A4 v Hz
IN_TUNE = 5         # +-5 centu = naladeno


def freq_to_note(freq):
    """Vrati (nota, centy), napr. 445 Hz -> ("A4", 19.6)."""
    n = 12 * math.log(freq / A4) / math.log(2)   # pultony od A4
    k = round(n)
    midi = 69 + k
    return NOTES[midi % 12] + str(midi // 12 - 1), (n - k) * 100


@micropython.viper
def _diff_v(x, d, w: int, lag_max: int):
    """Vnitrni smycka v 32bit cislech: |e| <= 2046 (10 bit), w <= 512."""
    px = ptr32(x)
    pd = ptr32(d)
    for tau in range(1, lag_max + 1):
        s = 0
        for j in range(w):
            e = px[j] - px[j + tau]
            s += e * e
        pd[tau] = s


def _diff(x, w, lag_max):
    """Rozdilova funkce d(tau) = soucet (x[j] - x[j+tau])^2 pres okno w."""
    d = array("i", bytes(4 * (lag_max + 1)))
    _diff_v(array("i", x), d, w, lag_max)
    return d


class Tuner:
    def __init__(self, rate=40000, step=2, fmin=70, fmax=1000,
                 threshold=0.15, min_amp=8):
        self.step = step                 # bereme kazdy step-ty vzorek
        self.rate = rate / step          # 40 kHz / 2 = 20 kHz staci
        self.lag_min = int(self.rate / fmax)
        self.lag_max = int(self.rate / fmin) + 1
        self.threshold = threshold       # mez YIN (mensi = prisnejsi)
        self.min_amp = min_amp           # tissi signal = ticho (v 10bit)

    def detect(self, samples):
        """Vrati (nota, freq_hz, centy), nebo None pri tichu / bez tonu.

        samples = vzorky 0-65535 z ADC (blok 1024 vzorku pri 40 kHz).
        """
        # 10 bitu staci a soucty zustanou male int (rychle v MicroPythonu)
        x = [s >> 6 for s in samples[::self.step]]
        if (max(x) - min(x)) // 2 < self.min_amp:
            return None
        mean = sum(x) // len(x)
        x = [v - mean for v in x]

        lag_max = self.lag_max
        w = len(x) - lag_max
        if w < self.lag_min:
            return None                  # moc kratky blok
        d = _diff(x, w, lag_max)

        # kumulativne normovana rozdilova funkce (YIN krok 3)
        c = [1.0] * (lag_max + 1)
        total = 0
        for tau in range(1, lag_max + 1):
            total += d[tau]
            c[tau] = d[tau] * tau / total if total else 1.0

        # prvni minimum pod mezi (YIN krok 4)
        tau = self.lag_min
        while tau < lag_max and c[tau] >= self.threshold:
            tau += 1
        if tau >= lag_max:
            return None                  # zadny jasny ton (sum)
        while tau + 1 < lag_max and c[tau + 1] < c[tau]:
            tau += 1

        # parabolicka interpolace -> presnost pod jeden vzorek
        a, b, e = c[tau - 1], c[tau], c[tau + 1]
        den = a - 2 * b + e
        shift = (a - e) / (2 * den) if den else 0

        freq = self.rate / (tau + shift)
        note, cents = freq_to_note(freq)
        return note, freq, cents
