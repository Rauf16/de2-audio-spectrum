# test_matrix.py – RGB LED matice 8x8 WS2812B (GP15)
#
# 1. Orientace: vlevo dole CERVENA, spodni radek doprava ZELENY,
#    levy sloupec nahoru MODRY. Kdyz je spodni radek "rozhazeny"
#    (pulka jinde), nastav SERPENTINE = True. Kdyz je obraz otoceny,
#    otoc matici nebo uprav Matrix.pixel().
# 2. Pak se postupne ukaze Rezim 1 (sloupce + peak hold), 2 (VU) a 3 (ladicka).
import math
import time
from matrix import Matrix

SERPENTINE = False


def main():
    mx = Matrix(15, bright=20, serpentine=SERPENTINE)
    np = mx.np
    print("Test matice bezi, Ctrl+C = konec")
    try:
        # --- orientace ---
        mx.clear()
        for i in range(8):
            np[mx.pixel(i, 0)] = (0, 20, 0)      # spodni radek zeleny
            np[mx.pixel(0, i)] = (0, 0, 20)      # levy sloupec modry
        np[mx.pixel(0, 0)] = (20, 0, 0)          # roh vlevo dole cerveny
        np.write()
        print("Orientace: cervena vlevo dole, zelena dole, modra vlevo")
        time.sleep(5)

        while True:
            # --- Rezim 1: vlnici se sloupce s peak hold ---
            print("Rezim 1: sloupce")
            peaks = [0] * 8
            for frame in range(120):
                heights = [int(4 + 4 * math.sin(frame / 6 + x)) for x in range(8)]
                for i in range(8):
                    if heights[i] >= peaks[i]:
                        peaks[i] = heights[i]
                    elif frame % 10 == 0:
                        peaks[i] -= 1
                mx.bars(heights, peaks)
                time.sleep_ms(33)

            # --- Rezim 2: VU od ticha po CLIP ---
            print("Rezim 2: VU metr")
            for k in range(100):
                db = -48 + k * 0.6
                mx.vu(db, db > -3)
                time.sleep_ms(50)

            # --- Rezim 3: naladeno / rozladeno ---
            print("Rezim 3: zelena / cervena")
            for ok in (True, False, True, False):
                mx.tuned(ok)
                time.sleep(1)
    except KeyboardInterrupt:
        mx.clear()
        print("Konec testu.")


if __name__ == "__main__":
    main()
