# test_mode1.py – Rezim 1 Spektrum: 8 pasem v dB, peak hold
#
# Na Pico: nahrat spectrum.py, display.py, matrix.py (+ audio_input.py)
#          a lib/sh1106.py, spustit tento soubor.
# Na PC (Thonny, lokalni Python): bez hardwaru, jen vypise urovne a overi je.
import math
import random
import time

try:
    from machine import I2C, Pin
    ON_PICO = True
except ImportError:                       # PC: spectrum.py je o slozku vys
    import sys
    sys.path.insert(0, __file__.rsplit("tests", 1)[0])
    ON_PICO = False

from spectrum import Spectrum, LABELS, CENTERS

USE_MATRIX = False   # True = kreslit i na RGB matici WS2812B (GP15)
USE_ADC = False      # True = skutecny zvuk z jacku misto testovaciho signalu
SERPENTINE = False   # matice zapojena "hadem" (overit tests/test_matrix.py)

RATE = 40000         # vzorkovaci frekvence
N = 1024             # pocet vzorku v jednom bloku
MID = 32768          # stred ADC (klidove napeti 1,65 V)
DB_MIN = -40         # prazdny sloupec
DB_MAX = 0           # plny sloupec
PEAK_DECAY_FRAMES = 10   # peak hold klesne o 1 radek za 10 snimku


# ---------- Testovaci signal (pozdeji nahradi ADC) ----------
def fake_samples(tones, noise=0.002):
    """Soucet sinusovek [(freq, amp), ...] + trochu sumu, jako z ADC 0-65535."""
    out = []
    for k in range(N):
        v = 0.0
        for f, a in tones:
            v += a * math.sin(2 * math.pi * f * k / RATE)
        v += noise * (random.random() - 0.5)
        out.append(max(0, min(65535, int(MID + 32767 * v))))
    return out


# Scenare: kazdy ton v jednom pasmu, pak smes a ticho
SCENES = [([(f, 0.7)], i) for i, f in enumerate(CENTERS)]   # ocekavane pasmo i
SCENES += [
    ([(125, 0.5), (1000, 0.2), (6000, 0.05)], 1),   # smes: nejsilnejsi 125 Hz
    ([], None),                                     # ticho -> vse dole
]


# ---------- Peak hold (stejne jako main.py) ----------
def to_height(db):
    """dB -> vyska sloupce 0-8."""
    db = max(DB_MIN, min(DB_MAX, db))
    return (db - DB_MIN) * 8 // (DB_MAX - DB_MIN)


def update_peaks(peaks, heights, frame):
    """Drzi maximum, kazdych PEAK_DECAY_FRAMES snimku klesne o 1 radek."""
    for i in range(8):
        if heights[i] >= peaks[i]:
            peaks[i] = heights[i]
        elif frame % PEAK_DECAY_FRAMES == 0:
            peaks[i] -= 1


# ---------- PC: kontrola vypoctu ----------
def run_pc():
    """Bez hardwaru: zkontroluje, ze je nejsilnejsi spravne pasmo."""
    spectrum = Spectrum(RATE, N, DB_MIN, DB_MAX)
    ok = True
    for tones, want in SCENES:
        levels = spectrum.raw_bands(fake_samples(tones))
        best = max(range(8), key=lambda i: levels[i])
        if want is None:
            good = max(levels) < DB_MIN
        else:
            expect = 20 * math.log10(max(a for _, a in tones))   # 0.7 -> -3 dB
            good = best == want and abs(levels[want] - expect) < 3
        ok = ok and good
        print("OK   " if good else "CHYBA", tones,
              " ".join(f"{LABELS[i]}:{levels[i]:6.1f}" for i in range(8)))
    print("Vse v poradku." if ok else "Nektere scenare nesedi!")
    return ok


# ---------- Pico: OLED (+ matice) ----------
def blocks():
    """Zdroj bloku: skutecny ADC, nebo scenare po 2 s."""
    if USE_ADC:
        from audio_input import AudioInput
        audio = AudioInput(26, N, RATE)
        while True:
            yield "ADC", audio.read_block()
    while True:
        for tones, _ in SCENES:
            end = time.ticks_add(time.ticks_ms(), 2000)
            while time.ticks_diff(end, time.ticks_ms()) > 0:
                yield tones, fake_samples(tones)


def main():
    from display import OledView
    i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000)
    if 0x3C not in i2c.scan():
        print("OLED nenalezen - zkontroluj zapojeni SDA/SCL/3V3/GND")
        return
    oled = OledView(i2c)
    mx = None
    if USE_MATRIX:
        from matrix import Matrix
        mx = Matrix(15, serpentine=SERPENTINE)
    spectrum = Spectrum(RATE, N, DB_MIN, DB_MAX)
    peaks = [0] * 8
    frame = 0

    print("Test Rezimu 1 bezi, Ctrl+C = konec")
    try:
        for name, samples in blocks():
            start = time.ticks_ms()
            levels = spectrum.bands(samples)
            ms = time.ticks_diff(time.ticks_ms(), start)
            print(name, levels, f"({ms} ms)")
            oled.show_spectrum(levels)
            if mx:
                heights = [to_height(db) for db in levels]
                frame += 1
                update_peaks(peaks, heights, frame)
                mx.bars(heights, peaks)
    except KeyboardInterrupt:
        oled.clear()
        if mx:
            mx.clear()
        print("Konec testu.")


if __name__ == "__main__":
    if ON_PICO:
        main()
    else:
        run_pc()
