# test_adc.py – audio vstup: ADC0 (GP26) 40 kHz pres DMA
#
# Pusť do jacku ton (napr. 1 kHz z aplikace generatoru v telefonu).
# Test vypise: dobu jednoho bloku (ma byt ~25,6 ms), min/max/stred,
# uroven RMS v dBFS a frekvenci odhadnutou z pruchodu nulou.
import math
import time
from audio_input import AudioInput

RATE = 40000
N = 1024


def stats(samples):
    n = len(samples)
    mean = sum(samples) / n
    rms = math.sqrt(sum((s - mean) ** 2 for s in samples) / n)
    rms_db = 20 * math.log10(max(rms, 1) / 32768)
    # pruchody stredem smerem nahoru -> perioda
    ups = 0
    for i in range(1, n):
        if samples[i - 1] < mean <= samples[i]:
            ups += 1
    freq = ups * RATE / n
    return min(samples), max(samples), mean, rms_db, freq


def main():
    audio = AudioInput(26, N, RATE)
    print("Test ADC bezi, Ctrl+C = konec")
    try:
        last = time.ticks_us()
        while True:
            samples = audio.read_block()
            now = time.ticks_us()
            ms = time.ticks_diff(now, last) / 1000
            last = now
            lo, hi, mean, rms_db, freq = stats(samples)
            print(f"blok {ms:5.1f} ms  min {lo:5d} max {hi:5d} "
                  f"stred {mean:7.0f}  RMS {rms_db:6.1f} dBFS  ~{freq:6.0f} Hz")
            # kdyz vypocet + vypis trva dele nez 25,6 ms, doba bloku = doba
            # vypoctu (DMA mezitim ceka) – frekvence tonu ale musi sedet
    except KeyboardInterrupt:
        audio.close()
        print("Konec testu.")


if __name__ == "__main__":
    main()
