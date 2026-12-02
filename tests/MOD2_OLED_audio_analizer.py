# test_mode2.py – Rezim 2 Hlasitost: RMS, peak, CLIP
#
# Na Pico: nahrat loudness.py, display.py, matrix.py (+ audio_input.py)
#          a lib/sh1106.py, spustit tento soubor.
# Na PC (Thonny, lokalni Python): bez hardwaru, jen vypise hodnoty a overi je.
import math
import time

try:
    from machine import I2C, Pin
    ON_PICO = True
except ImportError:                       # PC: loudness.py je o slozku vys
    import sys
    sys.path.insert(0, __file__.rsplit("tests", 1)[0])
    ON_PICO = False

from loudness import Loudness

USE_MATRIX = False   # True = kreslit i na RGB matici WS2812B (GP15)
USE_ADC = False      # True = skutecny zvuk z jacku misto testovaciho signalu
SERPENTINE = False   # matice zapojena "hadem" (overit tests/test_matrix.py)

RATE = 40000         # vzorkovaci frekvence
N = 1024             # pocet vzorku v jednom bloku
MID = 32768          # stred ADC (klidove napeti 1,65 V)


# ---------- Testovaci signal (pozdeji nahradi ADC) ----------
def fake_samples(amp, freq=1250, offset=0):
    """Sinusovka s amplitudou amp (1.0 = plny rozsah), orezana jako ADC."""
    out = []
    for k in range(N):
        v = MID + offset + amp * 32767 * math.sin(2 * math.pi * freq * k / RATE)
        out.append(max(0, min(65535, int(v))))
    return out


# ---------- PC: kontrola vypoctu ----------
def check(name, got, want, tol=0.3):
    good = abs(got - want) <= tol
    print("OK   " if good else "CHYBA", f"{name}: {got:6.1f} (ma byt {want:6.1f})")
    return good


def run_pc():
    loud = Loudness()
    ok = True
    for amp in (0.5, 0.1, 0.01):
        rms, peak, clip = loud.measure(fake_samples(amp))
        want = 20 * math.log10(amp)        # sinus: RMS = peak (AES17)
        ok &= check(f"sinus {amp}  RMS ", rms, want)
        ok &= check(f"sinus {amp}  peak", peak, want)
        ok &= not clip
    # posunuty stred (bias neni presne 1,65 V) nesmi nic zmenit
    rms, _, _ = loud.measure(fake_samples(0.1, offset=1500))
    ok &= check("sinus 0.1, stred +1500", rms, -20.0)
    # ticho
    rms, peak, clip = loud.measure([MID] * N)
    ok &= check("ticho RMS ", rms, -90.0)
    ok &= not clip
    # prebuzeni -> CLIP, a CLIP se drzi i v dalsim tichem bloku
    _, peak, clip = loud.measure(fake_samples(1.3))
    ok &= check("prebuzeni peak", peak, 0.0)
    print("OK   " if clip else "CHYBA", "prebuzeni CLIP:", clip)
    ok &= clip
    _, _, clip = loud.measure(fake_samples(0.1))
    print("OK   " if clip else "CHYBA", "CLIP drzen po prebuzeni:", clip)
    ok &= clip
    loud.reset()
    _, _, clip = loud.measure(fake_samples(0.1))
    print("OK   " if not clip else "CHYBA", "po resetu bez CLIP:", clip)
    ok &= not clip
    print("Vse v poradku." if ok else "Nektere kontroly nesedi!")
    return ok


# ---------- Pico: OLED (+ matice) ----------
def blocks():
    """Zdroj bloku: skutecny ADC, nebo sinus, ktery pomalu sili az do CLIP."""
    if USE_ADC:
        from audio_input import AudioInput
        audio = AudioInput(26, N, RATE)
        while True:
            yield audio.read_block()
    amp = 0.01
    while True:
        yield fake_samples(amp)
        amp *= 1.05
        if amp > 1.3:
            amp = 0.01                     # a znovu od zacatku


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
    loud = Loudness()
    peak_max = -99.0                       # nejvyssi peak (jako main.py)

    print("Test Rezimu 2 bezi, Ctrl+C = konec")
    try:
        for samples in blocks():
            start = time.ticks_ms()
            rms_db, peak_db, clip = loud.measure(samples)
            ms = time.ticks_diff(time.ticks_ms(), start)
            peak_max = max(peak_max, peak_db)
            print(f"RMS {rms_db:6.1f}  peak {peak_db:6.1f}  max {peak_max:6.1f}"
                  f"  {'CLIP' if clip else '    '}  ({ms} ms)")
            oled.show_loudness(rms_db, peak_max, clip)
            if mx:
                mx.vu(rms_db, clip)
            if peak_db < -40:              # novy nabeh -> vynulovat maximum
                peak_max = peak_db
            time.sleep_ms(50)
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
