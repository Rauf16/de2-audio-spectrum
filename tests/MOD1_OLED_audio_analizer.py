# test_mode1.py – Rezim 1 Spektrum: 8 pasem v dB, peak hold (testovaci signal)
#
# Na Pico: nahrat spectrum.py a lib/sh1106.py, spustit tento soubor.
# Na PC (Thonny, lokalni Python): bez OLED, jen vypise urovne a overi vysledky.
import math
import random
import time

try:
    from machine import I2C, Pin
    from sh1106 import SH1106_I2C
    ON_PICO = True
except ImportError:                       # PC: spectrum.py je o slozku vys
    import sys
    sys.path.insert(0, __file__.rsplit("tests", 1)[0])
    ON_PICO = False

from spectrum import Spectrum, LABELS, CENTERS

USE_MATRIX = False   # True = kreslit i na RGB matici WS2812B (GP15)

RATE = 40000         # vzorkovaci frekvence
N = 1024             # pocet vzorku v jednom bloku
MID = 32768          # stred ADC (klidove napeti 1,65 V)
DB_MIN = -40         # prazdny sloupec
DB_MAX = 0           # plny sloupec
BAR_X = 76           # kde na displeji zacina sloupec (px)
BAR_W = 128 - BAR_X  # maximalni delka sloupce = 52 px
PEAK_DECAY_FRAMES = 10   # peak hold klesne o 1 radek za 10 snimku
BRIGHT = 20          # jas matice 0-255 (setri proud)
SERPENTINE = True    # matice zapojena "hadem" (kazdy druhy radek obracene)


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


# ---------- OLED ----------
def draw_oled(oled, levels):
    """8 radku: frekvence, uroven v dB a sloupec (stejne jako OledView)."""
    oled.fill(0)
    for i in range(8):
        y = i * 8
        db = levels[i]
        oled.text(f"{LABELS[i]:>3} {db:>3}dB", 0, y)
        length = (db - DB_MIN) * BAR_W // (DB_MAX - DB_MIN)
        oled.fill_rect(BAR_X, y + 1, length, 6, 1)
    oled.show()


# ---------- RGB matice WS2812B ----------
if ON_PICO and USE_MATRIX:
    from neopixel import NeoPixel
    np = NeoPixel(Pin(15), 64)


def to_height(db):
    """dB -> vyska sloupce 0-8 (stejne jako main.py)."""
    db = max(DB_MIN, min(DB_MAX, db))
    return (db - DB_MIN) * 8 // (DB_MAX - DB_MIN)


def update_peaks(peaks, heights, frame):
    """Peak hold: drzi maximum, kazdych PEAK_DECAY_FRAMES snimku klesne o 1."""
    for i in range(8):
        if heights[i] >= peaks[i]:
            peaks[i] = heights[i]
        elif frame % PEAK_DECAY_FRAMES == 0:
            peaks[i] -= 1


def pixel(x, y):
    """Sloupec x 0-7 zleva, radek y 0-7 zespodu -> index LED."""
    row = 7 - y                      # data zacinaji vlevo nahore
    if SERPENTINE and row % 2:
        x = 7 - x
    return row * 8 + x


def row_color(y):
    """Spodni 4 radky zelene, 2 zlute, horni 2 cervene."""
    if y < 4:
        return (0, BRIGHT, 0)
    if y < 6:
        return (BRIGHT, BRIGHT, 0)
    return (BRIGHT, 0, 0)


def draw_matrix(heights, peaks):
    np.fill((0, 0, 0))
    for x in range(8):
        for y in range(heights[x]):
            np[pixel(x, y)] = row_color(y)
        if peaks[x] > heights[x]:    # tecka peak hold nad sloupcem
            np[pixel(x, peaks[x] - 1)] = (BRIGHT, BRIGHT, BRIGHT)
    np.write()


# ---------- Hlavni program ----------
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


def main():
    i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000)
    if 0x3C not in i2c.scan():
        print("OLED nenalezen - zkontroluj zapojeni SDA/SCL/3V3/GND")
        return
    oled = SH1106_I2C(i2c)
    spectrum = Spectrum(RATE, N, DB_MIN, DB_MAX)
    peaks = [0] * 8
    frame = 0

    print("Test Rezimu 1 bezi, Ctrl+C = konec")
    try:
        while True:
            for tones, _ in SCENES:
                end = time.ticks_add(time.ticks_ms(), 2000)   # 2 s na scenar
                while time.ticks_diff(end, time.ticks_ms()) > 0:
                    samples = fake_samples(tones)
                    start = time.ticks_ms()
                    levels = spectrum.bands(samples)
                    ms = time.ticks_diff(time.ticks_ms(), start)
                    print(tones, levels, f"({ms} ms)")
                    draw_oled(oled, levels)
                    if USE_MATRIX:
                        heights = [to_height(db) for db in levels]
                        frame += 1
                        update_peaks(peaks, heights, frame)
                        draw_matrix(heights, peaks)
    except KeyboardInterrupt:
        oled.fill(0)
        oled.show()
        if USE_MATRIX:
            np.fill((0, 0, 0))
            np.write()
        print("Konec testu.")


if __name__ == "__main__":
    if ON_PICO:
        main()
    else:
        run_pc()
