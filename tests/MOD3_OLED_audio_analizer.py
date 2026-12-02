# test_mode3.py – Rezim 3 Ladicka: nota, frekvence, centy (testovaci signal)
from machine import I2C, Pin
from sh1106 import SH1106_I2C
import math
import time
from tuner import Tuner, IN_TUNE

USE_MATRIX = False   # True = kreslit i na RGB matici WS2812B (GP15)

RATE = 40000         # vzorkovaci frekvence
N = 1024             # pocet vzorku v jednom bloku
MID = 32768          # stred ADC (klidove napeti 1,65 V)
BRIGHT = 20          # jas matice 0-255 (setri proud)


# ---------- Testovaci signal (pozdeji nahradi ADC) ----------
def fake_samples(freq, amp=0.3):
    """Ton s 2. a 3. harmonickou, jako struna."""
    out = []
    for k in range(N):
        t = 2 * math.pi * freq * k / RATE
        v = math.sin(t) + 0.5 * math.sin(2 * t) + 0.25 * math.sin(3 * t)
        out.append(int(MID + amp * 32767 * v / 1.75))
    return out


# ---------- OLED ----------
def draw_oled(oled, note, freq, cents):
    """Nota, frekvence, odchylka a sipka smerem k nejblizsi note."""
    oled.fill(0)
    oled.text("Ladicka", 0, 0)
    if note is None:
        oled.text("---", 52, 24)
        oled.show()
        return
    oled.text(f"Nota: {note}", 0, 16)
    oled.text(f"{freq:7.1f} Hz", 0, 28)
    oled.text(f"{cents:+4.0f} cent", 0, 40)
    if cents > IN_TUNE:
        oled.text("<<", 104, 40)      # moc vysoko -> povolit
    elif cents < -IN_TUNE:
        oled.text(">>", 104, 40)      # moc nizko -> pritahnout
    else:
        oled.text("OK", 104, 40)
    # stupnice -50..+50 centu, carka uprostred = presne
    oled.hline(4, 58, 120, 1)
    oled.vline(64, 52, 12, 1)
    x = 64 + int(cents * 60 / 50)
    oled.fill_rect(x - 2, 54, 5, 9, 1)
    oled.show()


# ---------- RGB matice WS2812B ----------
if USE_MATRIX:
    from neopixel import NeoPixel
    np = NeoPixel(Pin(15), 64)


def draw_matrix(note, cents):
    """Cela matice zelena = naladeno, cervena = rozladeno, ticho = zhasnuto."""
    if note is None:
        color = (0, 0, 0)
    elif abs(cents) <= IN_TUNE:
        color = (0, BRIGHT, 0)
    else:
        color = (BRIGHT, 0, 0)
    np.fill(color)
    np.write()


# ---------- Hlavni program ----------
def main():
    i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000)
    oled = SH1106_I2C(i2c)
    tuner = Tuner(RATE)

    freq = 425.0                 # ton pomalu prejede pres A4 (440 Hz)
    print("Test Rezimu 3 bezi, Ctrl+C = konec")
    try:
        while True:
            start = time.ticks_ms()
            r = tuner.detect(fake_samples(freq))
            ms = time.ticks_diff(time.ticks_ms(), start)
            note, f, cents = r if r else (None, 0, 0)
            print(f"vstup {freq:6.1f} Hz -> {note} {f:6.1f} Hz {cents:+5.1f} c ({ms} ms)")
            draw_oled(oled, note, f, cents)
            if USE_MATRIX:
                draw_matrix(note, cents)
            freq += 1
            if freq > 455:
                freq = 425.0
            time.sleep(0.2)
    except KeyboardInterrupt:
        oled.fill(0)
        oled.show()
        if USE_MATRIX:
            np.fill((0, 0, 0))
            np.write()
        print("Konec testu.")


if __name__ == "__main__":
    main()
