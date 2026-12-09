# audio_input.py – cteni ADC (GP26 jack / GP27 mikrofon) rychlosti 40 kHz
# pres DMA do dvou bufferu
#
# ADC bezi sam (rezim START_MANY) a kazdy vzorek posle do FIFO. DMA z FIFO
# kopiruje vzorky do bufferu bez zateze procesoru. Zatimco program zpracovava
# jeden buffer, DMA plni druhy (double buffer).
#
# Registry ADC podle datasheetu RP2040, kapitola 4.9.
from machine import ADC, Pin, mem32
from array import array
import rp2

ADC_BASE = 0x4004C000
ADC_CS = ADC_BASE + 0x00     # rizeni: EN, START_MANY, AINSEL
ADC_FCS = ADC_BASE + 0x08    # rizeni FIFO
ADC_FIFO = ADC_BASE + 0x0C   # vystup FIFO (odsud cte DMA)
ADC_DIV = ADC_BASE + 0x10    # delicka hodin -> vzorkovaci frekvence
DREQ_ADC = 36                # DMA pozadavek od ADC

ADC_CLOCK = 48_000_000       # ADC ma vlastni 48 MHz hodiny


class AudioInput:
    def __init__(self, pin=26, n=1024, rate=40000):
        """pin = GP26-28 (ADC0-2), n = vzorku v bloku, rate = vzorku za s."""
        self.n = n
        self.rate = rate
        self.bufs = (array("H", bytes(2 * n)), array("H", bytes(2 * n)))
        self.cur = 0                     # do ktereho bufferu prave pise DMA
        self.dma = rp2.DMA()
        # 16bit slova, cte se stale stejna adresa FIFO, zapis do bufferu
        self.ctrl = self.dma.pack_ctrl(size=1, inc_read=False, inc_write=True,
                                       treq_sel=DREQ_ADC)
        self.pin = None
        self.select(pin)

    def select(self, pin):
        """Prepnout vstup za behu (napr. 26 = jack, 27 = mikrofon).
        Dalsi read_block() uz vrati jen vzorky z noveho vstupu."""
        self.dma.active(0)               # rozpracovany blok zahodit
        ADC(Pin(pin))                    # nastavi pin jako analogovy vstup
        self.pin = pin
        # ADC: 1 vzorek za (DIV + 1) taktu 48 MHz -> 48 MHz / 1200 = 40 kHz
        mem32[ADC_CS] = 0                # zastavit, nez ho nastavime
        mem32[ADC_DIV] = (ADC_CLOCK // self.rate - 1) << 8
        # FIFO: EN (bit 0), DREQ_EN (bit 3), THRESH = 1 (bity 24-27)
        mem32[ADC_FCS] = 1 | (1 << 3) | (1 << 24)
        # CS: EN (bit 0), START_MANY (bit 3), AINSEL = kanal (bity 12-14)
        mem32[ADC_CS] = 1 | (1 << 3) | ((pin - 26) << 12)
        self._start(self.cur)

    def _start(self, i):
        """Vyprazdnit stare vzorky z FIFO a spustit DMA do bufferu i."""
        while (mem32[ADC_FCS] >> 16) & 0xF:   # LEVEL = pocet vzorku ve FIFO
            mem32[ADC_FIFO]
        mem32[ADC_FCS] |= (1 << 10) | (1 << 11)   # smazat priznaky UNDER/OVER
        self.dma.config(read=ADC_FIFO, write=self.bufs[i], count=self.n,
                        ctrl=self.ctrl, trigger=True)

    def read_block(self):
        """Pocka na plny buffer a vrati n vzorku 0-65535 (jako ADC.read_u16)."""
        while self.dma.active():
            pass
        done = self.cur
        self.cur ^= 1
        self._start(self.cur)            # DMA hned plni druhy buffer
        # 12bit vysledek -> 16 bitu, stejne meritko jako read_u16()
        return [(v << 4) | (v >> 8) for v in self.bufs[done]]

    def close(self):
        """Zastavit DMA a ADC (napr. na konci testu)."""
        self.dma.active(0)
        self.dma.close()
        mem32[ADC_CS] = 1                # ADC zapnuty, ale bez START_MANY
        mem32[ADC_FCS] = 0
