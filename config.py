# config.py – piny a nastaveni (podle tabulky Pinout v README)

# Piny
OLED_SDA = 4
OLED_SCL = 5
I2C_FREQ = 400_000
MATRIX_PIN = 15
ADC_PIN = 26             # vstup z jacku (ADC0)
MIC_PIN = 27             # mikrofon MAX9814 (ADC1)
BUTTON_PIN = 14

# Vzorkovani
SAMPLE_RATE = 40_000
BLOCK = 1024             # vzorku v jednom bloku (25,6 ms)

# Tlacitko
BUTTON_POLL_MS = 10
BUTTON_DEBOUNCE_MS = 20      # stisk; uvolneni a pauza po nem resi button.py
BUTTON_LONG_MS = 1000

# Displeje
DISPLAY_PERIOD_MS = 50   # ~20 fps
DB_MIN = -40             # Rezim 1: prazdny sloupec
DB_MAX = 0               # Rezim 1: plny sloupec
PEAK_DECAY_FRAMES = 10   # Rezim 1: peak hold klesne o 1 radek za 10 snimku
GAIN_DB = 10             # Rezim 1: zesileni spektra v dB (vic = citlivejsi)
MIC_GAIN_DB = 10         # Rezim 1: totez pro mikrofon (MAX9814, Gain na VDD = 40 dB)

# Prepnuti vstupu dvojklikem
DOUBLE_CLICK_MS = 350    # druhy stisk do teto doby po uvolneni = dvojklik
BANNER_MS = 1000         # jak dlouho OLED ukazuje novy vstup
