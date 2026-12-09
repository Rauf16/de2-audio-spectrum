# main.py – hlavni program
#   jadro 0: cteni ADC a vypocet aktivniho rezimu
#   jadro 1: tlacitko, OLED a RGB matice
#   kratky stisk = dalsi rezim, dlouhy stisk = reset maxima a peak hold,
#   dvojklik = prepnout vstup jack / mikrofon
import _thread
import time
from machine import I2C, Pin

import config
from audio_input import AudioInput
from spectrum import Spectrum
from loudness import Loudness
from tuner import Tuner, IN_TUNE
from display import OledView
from matrix import Matrix
from button import Button, SHORT, LONG, DOUBLE

SPECTRUM, LOUDNESS, TUNER = 0, 1, 2
MODE_NAMES = ("Spektrum", "Hlasitost", "Ladicka")

JACK, MIC = 0, 1
SOURCE_NAMES = ("Jack", "Mikrofon")
SOURCE_PINS = (config.ADC_PIN, config.MIC_PIN)
SOURCE_GAIN = (config.GAIN_DB, config.MIC_GAIN_DB)

# --- sdileny stav mezi jadry (chraneny zamkem) ---
lock = _thread.allocate_lock()
mode = SPECTRUM
source = JACK        # aktivni vstup
result = None        # (rezim, data) z posledniho bloku
seq = 0              # cislo vysledku, roste s kazdym novym blokem
msg = None           # text k vypsani; print() smi volat jen jadro 0,
                     # print z jadra 1 muze zaseknout USB konzoli


# ---------- Jadro 0: zvuk a vypocty ----------
def audio_loop():
    global result, seq, msg
    src = JACK
    audio = AudioInput(SOURCE_PINS[src], config.BLOCK)
    spectrum = Spectrum(offset=SOURCE_GAIN[src])
    loudness = Loudness()
    tuner = Tuner(config.SAMPLE_RATE)

    while True:
        if source != src:                 # dvojklik -> jiny vstup
            src = source
            audio.select(SOURCE_PINS[src])
            spectrum.offset = SOURCE_GAIN[src]
            spectrum.reset()
            loudness.reset()
        samples = audio.read_block()
        m = mode                          # jeden rezim pro cely blok
        if m == SPECTRUM:
            data = spectrum.bands(samples)
        elif m == LOUDNESS:
            data = loudness.measure(samples)
        else:
            data = tuner.detect(samples)
        with lock:
            result = (m, data)
            seq += 1
            text, msg = msg, None
        if text:
            print(text)


# ---------- Jadro 1: tlacitko a displeje ----------
def to_height(db):
    """dB -> vyska sloupce 0-8 na matici."""
    db = max(config.DB_MIN, min(config.DB_MAX, db))
    return (db - config.DB_MIN) * 8 // (config.DB_MAX - config.DB_MIN)


def ui_loop():
    global mode, source, msg
    i2c = I2C(0, sda=Pin(config.OLED_SDA), scl=Pin(config.OLED_SCL),
              freq=config.I2C_FREQ)
    oled = OledView(i2c)
    mx = Matrix(config.MATRIX_PIN)
    button = Button(config.BUTTON_PIN, config.BUTTON_DEBOUNCE_MS,
                    config.BUTTON_LONG_MS,
                    double_ms=config.DOUBLE_CLICK_MS)

    peaks = [0] * 8          # Rezim 1: peak hold pro kazdy sloupec
    frame = 0
    peak_max = -99.0         # Rezim 2: nejvyssi peak od posledniho resetu
    last_seq = -1
    last_draw = time.ticks_ms()
    banner_until = last_draw     # do kdy ukazovat hlasku o vstupu

    while True:
        # --- tlacitko ---
        event = button.poll()
        if event == SHORT:
            with lock:
                mode = (mode + 1) % 3
                msg = "Rezim: " + MODE_NAMES[mode]
            mx.clear()
        elif event == LONG:
            peaks = [0] * 8
            peak_max = -99.0
            with lock:
                msg = "Reset maxima a peak hold"
        elif event == DOUBLE:
            with lock:
                source ^= 1
                msg = "Vstup: " + SOURCE_NAMES[source]
            peaks = [0] * 8
            peak_max = -99.0
            mx.clear()
            oled.show_message("Vstup", SOURCE_NAMES[source])
            banner_until = time.ticks_add(time.ticks_ms(), config.BANNER_MS)

        # --- displeje ~20 fps, jen kdyz je novy vysledek pro aktualni rezim ---
        now = time.ticks_ms()
        if (time.ticks_diff(now, last_draw) >= config.DISPLAY_PERIOD_MS
                and time.ticks_diff(now, banner_until) >= 0):
            with lock:
                r, s = result, seq
            if r is not None and s != last_seq and r[0] == mode:
                last_seq = s
                last_draw = now
                m, data = r
                if m == SPECTRUM:
                    heights = [to_height(db) for db in data]
                    frame += 1
                    for i in range(8):
                        if heights[i] >= peaks[i]:
                            peaks[i] = heights[i]
                        elif frame % config.PEAK_DECAY_FRAMES == 0:
                            peaks[i] -= 1
                    oled.show_spectrum(data)
                    mx.bars(heights, peaks)
                elif m == LOUDNESS:
                    rms_db, peak_db, clip = data
                    peak_max = max(peak_max, peak_db)
                    oled.show_loudness(rms_db, peak_max, clip)
                    mx.vu(rms_db, clip)
                else:
                    if data is None:              # ticho / zadny ton
                        oled.show_tuner(None, 0, 0)
                        mx.clear()
                    else:
                        note, freq, cents = data
                        oled.show_tuner(note, freq, cents)
                        mx.tuned(abs(cents) <= IN_TUNE)

        time.sleep_ms(config.BUTTON_POLL_MS)


_thread.start_new_thread(ui_loop, ())
audio_loop()
