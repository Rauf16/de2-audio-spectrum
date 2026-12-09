# display.py – OLED SH1106 128x64: obrazovky pro vsechny 3 rezimy
#   show_spectrum – Rezim 1: 8 pasem, frekvence, uroven v dB a sloupec
#   show_loudness – Rezim 2: RMS, peak, blikajici CLIP
#   show_tuner    – Rezim 3: nota, frekvence, centy, sipka
#   show_message  – kratka hlaska (napr. prepnuti vstupu)
import time
from sh1106 import SH1106_I2C

try:
    from tuner import IN_TUNE
except ImportError:
    IN_TUNE = 5                       # +-5 centu = naladeno

BANDS = ("63", "125", "250", "500", "1k", "2k", "4k", "8k")

SPEC_DB_MIN = -40     # Rezim 1: prazdny sloupec
SPEC_DB_MAX = 0       # Rezim 1: plny sloupec
BAR_X = 76            # Rezim 1: kde zacina sloupec (px)
BAR_W = 128 - BAR_X   # Rezim 1: max. delka sloupce = 52 px

LOUD_DB_MIN = -48     # Rezim 2: prazdny sloupec RMS
BLINK_MS = 250        # perioda blikani CLIP


def blink_on():
    """Strida zapnuto/vypnuto po BLINK_MS, nezavisle na snimkove frekvenci."""
    return (time.ticks_ms() // BLINK_MS) % 2 == 0


class _NoOled:
    """Nahrada, kdyz OLED neodpovida: vsechno kresleni se ignoruje."""
    def __getattr__(self, name):
        return lambda *args: None


class OledView:
    def __init__(self, i2c):
        try:
            self.oled = SH1106_I2C(i2c)
            self.ok = True
        except OSError as e:          # OLED neni pripojeny -> bez displeje
            print("OLED nenalezen (%s) - zkontroluj SDA/SCL/3V3/GND" % e)
            self.oled = _NoOled()
            self.ok = False

    # ---------- Rezim 1: Spektrum ----------
    def show_spectrum(self, levels):
        """levels = 8 urovni v dB (cela cisla), 63 Hz ... 8 kHz."""
        o = self.oled
        o.fill(0)
        for i in range(8):
            y = i * 8                         # kazdy radek je 8 px vysoky
            db = max(SPEC_DB_MIN, min(SPEC_DB_MAX, int(levels[i])))
            o.text(f"{BANDS[i]:>3} {db:>3}dB", 0, y)
            length = (db - SPEC_DB_MIN) * BAR_W // (SPEC_DB_MAX - SPEC_DB_MIN)
            o.fill_rect(BAR_X, y + 1, length, 6, 1)
        o.show()

    # ---------- Rezim 2: Hlasitost ----------
    def show_loudness(self, rms_db, peak_db, clip):
        o = self.oled
        o.fill(0)
        o.text("Hlasitost", 0, 0)
        o.text(f"RMS :{rms_db:6.1f} dBFS", 0, 16)
        o.text(f"Peak:{peak_db:6.1f} dBFS", 0, 28)
        # sloupec RMS pres celou sirku
        length = int((max(rms_db, LOUD_DB_MIN) - LOUD_DB_MIN) * 128 / -LOUD_DB_MIN)
        o.rect(0, 40, 128, 8, 1)
        o.fill_rect(0, 40, min(length, 128), 8, 1)
        if clip and blink_on():
            o.fill_rect(40, 52, 48, 12, 1)
            o.text("CLIP", 48, 54, 0)        # cerny text na bilem
        o.show()

    # ---------- Rezim 3: Ladicka ----------
    def show_tuner(self, note, freq, cents):
        """note = None -> ticho / zadny ton."""
        o = self.oled
        o.fill(0)
        o.text("Ladicka", 0, 0)
        if note is None:
            o.text("---", 52, 24)
            o.show()
            return
        o.text(f"Nota: {note}", 0, 16)
        o.text(f"{freq:7.1f} Hz", 0, 28)
        o.text(f"{cents:+4.0f} cent", 0, 40)
        if cents > IN_TUNE:
            o.text("<<", 104, 40)            # moc vysoko -> povolit
        elif cents < -IN_TUNE:
            o.text(">>", 104, 40)            # moc nizko -> pritahnout
        else:
            o.text("OK", 104, 40)
        # stupnice -50..+50 centu, carka uprostred = presne
        o.hline(4, 58, 120, 1)
        o.vline(64, 52, 12, 1)
        x = 64 + int(max(-50, min(50, cents)) * 60 / 50)
        o.fill_rect(x - 2, 54, 5, 9, 1)
        o.show()

    # ---------- Hlaska pres celou obrazovku ----------
    def show_message(self, title, text):
        o = self.oled
        o.fill(0)
        o.rect(0, 0, 128, 64, 1)
        o.text(title, (128 - 8 * len(title)) // 2, 16)
        o.text(text, (128 - 8 * len(text)) // 2, 36)
        o.show()

    def clear(self):
        self.oled.fill(0)
        self.oled.show()

    def off(self):
        self.clear()
        self.oled.poweroff()
