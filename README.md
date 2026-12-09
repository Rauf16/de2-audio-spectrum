# Audio spectrum analyzer

DE2 team project – Raspberry Pi Pico W, MicroPython.

## Goal

A pocket-size, real-time audio analyzer built on a Raspberry Pi Pico W.
Plug in a phone or PC through a 3.5 mm jack – or switch to the built-in
microphone – and the device instantly shows what the sound is made of:
which frequencies it contains, how loud it is, and which musical note is
playing.

### Why it is useful
- **Musicians** can tune an instrument with the built-in tuner (±5 cents)
  without a phone app or a separate tuner.
- **Recording and streaming:** the loudness mode shows RMS and peak level
  in dBFS and warns before the signal clips, so distortion is caught early.
- **Music visualization:** the RGB matrix turns any music into a live,
  colourful spectrum.
- **Sound in the room:** with the MAX9814 microphone it analyses live
  sound – voice, an acoustic instrument or room noise – without any cable.
- **Education:** it makes signal processing visible – sampling, frequency
  bands, decibels and FFT are shown live instead of only in formulas.

### What the project demonstrates
- **Analog design:** summing L+R channels, DC bias to 1.65 V and an
  anti-aliasing low-pass filter, so a line-level signal can be safely
  measured by the 3.3 V ADC.
- **Second input:** MAX9814 microphone amplifier with automatic gain
  control on ADC1; the ADC input is switched while running.
- **Fast sampling:** ADC at 40 kHz with DMA into a double buffer.
- **Digital signal processing on a microcontroller:** windowing, FFT,
  band levels in dB, RMS/peak measurement and pitch detection.
- **Dual-core design:** core 0 processes the audio, core 1 drives the
  displays and the button, so the picture stays smooth.
- **Two outputs:** a detailed view on the OLED (I2C) and a colourful
  overview on the 8×8 RGB LED matrix (WS2812B).
- **Simple control:** one button – short press, double click and long
  press; presses are captured by an interrupt with exact timestamps.

## Modes

**Mode 1 – Spectrum.** Shows the distribution of sound in 8 frequency bands
(63, 125, 250, 500 Hz, 1, 2, 4, 8 kHz).
- Display: level of each band in dB and its frequency
- Matrix: 8 colour columns (green → yellow → red) with peak hold

**Mode 2 – Loudness.** Measures the signal level in dBFS.
- Display: RMS, sample peak, CLIP warning
- Matrix: full-width VU meter, the top row blinks red on clipping

**Mode 3 – Tuner.** Detects the dominant frequency.
- Display: note (e.g. A), frequency in Hz, deviation in cents,
  arrow left or right towards the nearest note
- Matrix: green = in tune (±5 cents), red = out of tune

**Controls (one button):**
- short press = next mode (Spectrum → Loudness → Tuner)
- double click = switch input: 3.5 mm jack ↔ microphone (the OLED shows
  "Vstup: Jack / Mikrofon" for 1 s)
- long press (1 s) = reset maximum and peak hold

All three modes work with both inputs.

## Hardware
- Raspberry Pi Pico W
<img width="381" height="362" alt="Raspberry Pi Pico W" src="https://github.com/user-attachments/assets/4b0e7267-abc3-4ef9-97b1-bd217b710f5b" />

- 3.5 mm jack input (terminal block adapter)
<img width="300" height="300" alt="3.5 mm jack adapter" src="https://github.com/user-attachments/assets/5e017909-6b22-43fe-9363-4b1f72a9ab33" />

- RGB LED matrix 8×8 NeoPixel WS2812B
<img width="310" height="310" alt="RGB LED matrix WS2812B" src="https://github.com/user-attachments/assets/c2abd4b4-54a5-4cb0-95b8-2cf05734dea7" />

- OLED display SH1106 128×64, I2C
<img width="347" height="347" alt="OLED display SH1106" src="https://github.com/user-attachments/assets/26414cce-aebc-4082-8466-b7432d8be895" />

- Microphone amplifier MAX9814 with electret microphone and AGC
  (gain 40/50/60 dB, output 2 Vpp max, DC offset 1.25 V)
<img width="400" alt="MAX9814 microphone module" src="docs/max9814.jpg" />

  *Image: Adafruit, product 1713.*



## Block diagram

```mermaid
flowchart TB
  SRC[Audio source<br/>phone / PC]
  MIC[Microphone<br/>MAX9814, AGC<br/>gain 40 dB]

  subgraph AFE[Analog front-end]
    direction LR
    MIX[L+R summing<br/>2× 10k] --> CAP[DC blocking<br/>1 µF] --> BIAS[Bias to 1.65 V<br/>divider 2× 100k] --> LPF[Low-pass filter<br/>~16 kHz]
  end

  subgraph PICO[Raspberry Pi Pico W]
    direction LR
    ADC[ADC 40 kHz<br/>ADC0 GP26 = jack<br/>ADC1 GP27 = mic] -->|DMA| BUF[Double buffer<br/>2× 1024 samples] --> C0[Core 0<br/>window + FFT<br/>32 + 8 bands] -->|band levels| C1[Core 1<br/>display + control]
  end

  BTN[Button GP14<br/>short / double / long]
  PWR[USB 5 V]
  OLED[OLED SH1106<br/>128×64 px<br/>detailed spectrum]
  RGB[RGB matrix 8×8<br/>WS2812B<br/>8 bands]
  PC[PC<br/>Python logging]

  SRC -->|3.5 mm jack L+R| AFE
  AFE -->|0–3.3 V<br/>GP26| PICO
  MIC -->|1.25 V ± 1 V<br/>GP27| PICO
  BTN --> PICO
  PWR --> PICO
  PICO -->|I2C0 SDA/SCL| OLED
  PICO -->|PIO GP15<br/>via 330 Ω| RGB
  PICO <-->|USB serial| PC
  PWR -->|VBUS 5 V<br/>+ 1000 µF| RGB
```

## Schematic (KiCad)

KiCad 10 project in [`hardware/`](hardware/), PDF: [`audio-analyzer-schematic.pdf`](hardware/audio-analyzer-schematic.pdf).

![Schematic](hardware/audio-analyzer.svg)


## Pinout

Board: Raspberry Pi Pico W on DFRobot Pico Gravity Board.

| Device | Device pin | Pico W GPIO | Physical pin | Gravity Board header |
| --- | --- | --- | --- | --- |
| OLED SH1106 | VCC | 3V3(OUT) | 36 | I2C0 – 3V3 |
| OLED SH1106 | GND | GND | 38 | I2C0 – GND |
| OLED SH1106 | SDA | GP4 (I2C0 SDA) | 6 | I2C0 – D/4 |
| OLED SH1106 | SCK | GP5 (I2C0 SCL) | 7 | I2C0 – C/5 |
| RGB matrix WS2812B | DIN | GP15, via 330 Ω | 20 | Digital – GP15 |
| RGB matrix WS2812B | 5V | VBUS (5 V), 1000 µF to GND | 40 | VBUS (center header) |
| RGB matrix WS2812B | GND | GND | 38 | Digital – GND |
| Analog front-end | output | GP26 (ADC0) | 31 | Analog – A/26 |
| Analog front-end | supply | 3V3(OUT) | 36 | Analog – 3V3 |
| Microphone MAX9814 | Out | GP27 (ADC1) | 32 | Analog – A/27 |
| Microphone MAX9814 | Vdd | 3V3(OUT) | 36 | Analog – 3V3 |
| Microphone MAX9814 | GND | GND | 38 | Analog – GND |
| Microphone MAX9814 | Gain | to Vdd → 40 dB (floating = 60 dB clipped) | – | – |
| Microphone MAX9814 | AR | not connected (default attack/release) | – | – |
| Button | signal | GP14 | 19 | Digital – GP14 |

## Timing of tasks

Planned values, to be verified by measurement.

| Task | Runs on | Rate / period | Note |
| --- | --- | --- | --- |
| ADC sampling | DMA | 40 kHz | no CPU load |
| New block ready | DMA → core 0 | every 25.6 ms | 1024 samples / 40 kHz |
| Window + FFT + bands | core 0 | once per block | must finish in < 25.6 ms, otherwise smaller block or `ulab` |
| Loudness / tuner calculation | core 0 | once per block | depends on the active mode |
| OLED refresh | core 1 | target ~20 fps (50 ms) | full frame over I2C at 400 kHz takes ≈ 25 ms |
| RGB matrix refresh | core 1 | target ~30 fps | data for 64 LEDs ≈ 2 ms |
| Button | IRQ + core 1 | every edge, evaluated every ~10 ms | press 20 ms, release 50 ms, double click < 350 ms, long press ≥ 1 s |
| Input switch (jack ↔ mic) | core 0 | on double click | ADC channel changed while running, next block (25.6 ms) is from the new input |
| USB serial logging | core 1 | optional, ~10 Hz | for recording on PC |


## Bill of materials

Reference designators as in the KiCad schematic.

| Ref | Qty | Part | Value / type | Note |
| --- | --- | --- | --- | --- |
| A1 | 1 | Raspberry Pi Pico W | RP2040, MicroPython 1.29 | |
| – | 1 | DFRobot Pico Gravity expansion board | DFR0848 | headers for the modules |
| J1 | 1 | 3.5 mm stereo jack | jack → terminal block adapter | line input L, R, GND |
| U1 | 1 | Microphone amplifier module | MAX9814 with electret mic (Adafruit 1713) | Gain pin to Vdd = 40 dB |
| J2 | 1 | OLED display | SH1106, 128×64, I2C | |
| J3 | 1 | RGB LED matrix | 8×8 WS2812B (NeoPixel) | powered from VBUS 5 V |
| SW1 | 1 | Push button | Omron B3F-1000 | to GND, internal pull-up |
| R1, R2 | 2 | Resistor | 10 kΩ, 0.25 W | L + R summing |
| R3, R4 | 2 | Resistor | 100 kΩ, 0.25 W | bias divider 1.65 V |
| R5 | 1 | Resistor | 1 kΩ, 0.25 W | ADC input, low-pass with C2 |
| R6 | 1 | Resistor | 330 Ω, 0.25 W | WS2812B data line |
| C1 | 1 | Capacitor | 1 µF | DC blocking (1 µF 35 V tantalum used on the breadboard: + to the bias side) |
| C2 | 1 | Capacitor | 10 nF, ceramic | low-pass filter on ADC0 |
| C3 | 1 | Electrolytic capacitor | 470 µF (1000 µF also OK), ≥ 10 V | RGB matrix supply buffer |
| – | 1 | Solderless breadboard + jumper wires | | prototype |
| – | 1 | USB cable (data) | micro-USB | power + programming |

## State machine

The device has two independent states: the **mode** (what is computed and
shown) and the **input** (where the samples come from). Short press and long
press act on the mode, double click on the input.

```mermaid
stateDiagram-v2
  state "Audio analyzer" as Device {
    state "Mode" as Mode {
      [*] --> Spectrum
      Spectrum --> Loudness : short press
      Loudness --> Tuner : short press
      Tuner --> Spectrum : short press
      Spectrum --> Spectrum : long press / reset peak hold
      Loudness --> Loudness : long press / reset max peak
    }
    --
    state "Input" as Input {
      [*] --> Jack
      Jack --> Microphone : double click
      Microphone --> Jack : double click
    }
  }
```

The button itself is a small state machine (`button.py`). Every edge is
stored by an interrupt with its time, so the decision does not depend on how
busy the display loop is.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> Released
  Released --> Pressed : low ≥ 20 ms
  Pressed --> WaitSecond : high ≥ 50 ms
  Pressed --> Held : held ≥ 1 s / LONG
  Held --> Released : high ≥ 50 ms
  WaitSecond --> Released : no press in 350 ms / SHORT
  WaitSecond --> SecondPress : press within 350 ms
  SecondPress --> Released : high ≥ 50 ms / DOUBLE
  SecondPress --> Held : held ≥ 1 s / LONG
```

## Software and libraries

| Item | Version / source | Used for |
| --- | --- | --- |
| MicroPython firmware | v1.29.0 (2026-08-24), RPI_PICO_W, micropython.org | runtime |
| `machine` (Pin, I2C, ADC) | built-in | hardware access |
| `neopixel` | built-in | RGB LED matrix |
| `math`, `time`, `random` | built-in | calculations, timing, test data |
| `sh1106.py` | driver supplied in DE2 Lab 6 | OLED display |
| `ulab` | planned, only if pure-Python FFT is too slow | FFT |
| Thonny | TBD | IDE |

## Repository structure

```
de2-audio-spectrum/
├── README.md
├── main.py               main loop, mode and input switching
├── config.py             pins and settings
├── audio_input.py        ADC sampling, jack / microphone switching
├── spectrum.py           FFT and frequency bands – Mode 1 (TBD)
├── loudness.py           RMS, peak, clipping – Mode 2 (TBD)
├── tuner.py              dominant frequency, note, cents – Mode 3 (TBD)
├── display.py            OLED output (TBD)
├── matrix.py             RGB LED matrix output (TBD)
├── lib/
│   └── sh1106.py         OLED driver
├── tests/
│   ├── test_oled.py      OLED – Mode 1 layout
│   ├── test_mode2.py     OLED – Mode 2 layout
│   ├── test_matrix.py    RGB matrix
│   ├── test_adc.py       audio input
│   └── test_button.py    button (TBD)
├── hardware/
│   ├── audio-analyzer.kicad_pro / _sch / _pcb   KiCad 10 project
│   ├── audio-analyzer-schematic.pdf
│   └── audio-analyzer.svg   schematic image
└── docs/
    ├── max9814.jpg       microphone module photo
    ├── block_diagram.png
    └── wiring.png        (TBD)
```

## Classes / API (draft)

### `AudioInput` – audio_input.py
- `AudioInput(pin=26, n=1024, rate=40000)` – ADC input on GP26, DMA double buffer
- `read_block()` → list of n samples (0–65535)
- `select(pin)` – switch input while running (26 = jack, 27 = microphone)

### `Spectrum` – spectrum.py
- `bands(samples)` → 8 levels in dB (63 Hz, 125 Hz … 8 kHz)

### `Loudness` – loudness.py
- `measure(samples)` → (rms_dbfs, peak_dbfs, clip)

### `Tuner` – tuner.py
- `detect(samples)` → (note, freq_hz, cents)

### `OledView` – display.py
- `show_spectrum(levels)` – Mode 1
- `show_loudness(rms, peak, clip)` – Mode 2
- `show_tuner(note, freq_hz, cents)` – Mode 3
- `show_message(title, text)` – full-screen message (e.g. input switched)

### `Matrix` – matrix.py
- `bars(heights, peaks)` – 8 columns, height 0–8, green → yellow → red, peak hold dots
- `vu(level, clip)` – full-width VU meter, top row blinks red on clip
- `tuned(ok)` – whole matrix green (in tune) or red (out of tune)
- `clear()`

### Button – GP14
- `Button(pin=14, debounce_ms=20, long_ms=1000, release_ms=50, double_ms=350)`
- `poll()` → `SHORT`, `DOUBLE`, `LONG` or `None`
- short press = next mode (Spectrum → Loudness → Tuner)
- double click = switch input jack ↔ microphone
- long press = reset maximum and peak hold

## Component tests

| Component | Interface / pins | Test file | Status |
| --- | --- | --- | --- |
| OLED SH1106 128×64 – Mode 1 layout (spectrum) | I2C0, GP4/GP5 | `tests/test_oled.py` | works |
| OLED SH1106 128×64 – Mode 2 layout (loudness) | I2C0, GP4/GP5 | `tests/test_mode2.py` | works |
| RGB LED matrix 8×8 WS2812B | GP15 | `tests/test_matrix.py` | not tested yet |
| Audio input (jack + analog front-end) | ADC0, GP26 | `tests/test_adc.py` | not tested yet |
| Microphone MAX9814 | ADC1, GP27 | measured on the Pico | works – with Gain floating (60 dB) the output clipped at 0 V, with Gain to Vdd (40 dB) 0.42–2.13 V, RMS −10 to −20 dBFS |
| Button (mode select) | GPIO, GP14 | `tests/test_button.py` | not tested yet |

Tests for Modes 1 and 2 use generated test data, not real audio yet.

## Team

| Name | Part |
| --- | --- |
| Rauf Iusupov | Hardware + Mode 2 Loudness (RMS, peak, clipping, VU meter) |
| Marek Malina | Mode 1 Spectrum (FFT, 8 bands, peak hold) |
| Jaroslav Kapaňa | Mode 3 Tuner + main.py, button, mode switching |
| All | README, poster, video, testing |

