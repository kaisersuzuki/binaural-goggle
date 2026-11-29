# Rev 2 design spec: light-and-sound goggles

Status: **draft for review**, 2026-11-29. Nothing here is built or tested yet. Rev 1.1 (the dsPIC board) is retired; nothing from it carries over except lessons.

## 1. Goal

A device that uses synchronised flicker light and sound to bring on deep meditative states and closed-eye visual hallucinations, and that is pleasant to use:
- quiet when idle
- no clicks or harsh edges
- sessions that fade in and out
- one knob for the common actions, plus a phone page for everything else
- packs away: goggles and cable unplug from the box

The goggles are hard-wired to a removable cable that plugs into a small control box. Headphones plug into the box.

## 2. Stimulation requirements

What the hardware must be able to produce, and where the numbers come from.

| Requirement | Range | Basis |
|---|---|---|
| Flicker frequency | 0.5-40 Hz, glides between values | Tested ranges were 3-18 Hz [1][2]. 10 Hz gave the strongest effects in both. [2] cites earlier reports of effects between about 5 and 30 Hz. The 40 Hz top is headroom, not evidence-based |
| Flicker waveform | square (sharp), soft square, sine; duty 10-90 % | Studies used stroboscopic (square) flicker [1][2]; soft edges and sine for gentler sessions |
| Rhythm | rhythmic, plus an arrhythmic option | 10 Hz rhythmic flicker gave the most intense geometric patterns; arrhythmic flicker was weaker [2] |
| Per-eye control | independent colour and brightness, phase offset 0-360° (in-phase, alternating) | Standard in light-and-sound machines; costs nothing extra with addressable LEDs |
| Field | uniform, full field through closed lids, high peak brightness | Flicker studies use full-field light through closed eyes [1][2]. Point sources are less effective, hence diffusers (section 5) |
| Colour | full RGB with smooth low-level dimming | Closed eyelids pass mostly red, so colours read differently with eyes closed; slow fades must not step |
| Steady mode | no flicker: uniform colour plus noise (Ganzfeld) | A separate, well-known technique, included as a mode; not researched for this spec |
| Audio beat | binaural, monaural, isochronic, each locked to the light phase | Binaural beats entrain the cortex only weakly; monaural beats do so more strongly [3][4]. Isochronic tones have little peer-reviewed evidence. Offer all three, default binaural plus monaural |
| Audio bed | pink/brown noise, filtered "ocean" noise, drone pads, mixed under the beat | For comfort; masks room noise |
| Sync | light and sound from one clock, offset under 2 ms | One processor makes this structural (section 4) |

Sources:
1. Bartossek et al., *Altered states phenomena induced by visual flicker light stimulation*, PLOS ONE 2021. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8248711/
2. *Effect of frequency and rhythmicity on flicker light-induced hallucinatory phenomena*, PLOS ONE 2023 (tested 3, 8, 10 and 18 Hz). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10089352/
3. Orozco Perez et al., *Binaural beats through the auditory pathway*, eNeuro 2020. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7082494/
4. Engelbregt et al., *Effects of binaural and monaural beat stimulation on attention and EEG*, Exp Brain Res 2021. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8448709/

## 3. Architecture

```
USB-C 5 V ──┬── input protection ──┬── LED load switch ── RJ45 ══ slim Cat6 ══ eye board L ── eye board R
            │                      │   (EN pulled down)    (plug ID)            7x RGB          7x RGB
            │                      ├── 3.3 V buck ── ESP32-S3 (WiFi, web UI, audio + light engine)
            │                      │                   │ I2S         │ SPI (clock + data, via 5 V buffer)
            │                      └── audio LDO ── PCM5102A DAC ── attenuator ── TPA6132A2 ── 3.5 mm jack
            └── USB data ── ESP32-S3 native USB (flashing, logs)
                              knob (rotary encoder + push), status LED
```

What changed from rev 1.1, and why:

| Rev 1.1 | Rev 2 | Why |
|---|---|---|
| dsPIC + ESP32, UART link | ESP32-S3 only | One firmware and one toolchain. Sync comes for free. No PICkit or MPLAB |
| PWM audio through RC filter and digital pots | I2S DAC (PCM5102A) | Clean 24-bit sine and noise; volume in software |
| 6 LED channels, NPN switches, 8-wire harness | Addressable clocked RGB LEDs on small eye boards | 4 signals to the goggles; per-LED colour; smooth dimming; no LED drivers on the main board |
| Wall adapter 7.5-9 V, linear regulators | USB-C 5 V; buck for 3.3 V | Any phone charger or power bank works; little heat |
| Headers, Dupont harness, panel plate | All connectors on the board edge | No internal wiring; the enclosure is just a shell |
| PICkit + USB-UART adapter | USB-C native USB on the S3 | Flash with one cable; then over WiFi |

## 4. Key decisions

### 4.1 Controller: ESP32-S3-WROOM-1-N16R8
- 16 MB flash holds the web UI, presets and a few ambient sound beds; 8 MB PSRAM is for audio buffers.
- Native USB on GPIO19/20 handles flashing and the serial console with no adapter.
- The audio engine renders samples into I2S DMA buffers. The light engine computes LED frames at 1 kHz from the same phase accumulator, timed by the I2S sample count, and offset by the DMA buffer latency so light and sound line up.

### 4.2 Light: SK9822 RGB LEDs, 7 per eye, behind a diffuser
- **Part:** SK9822, 5050 package, LCSC **C2829089**, about 39,600 in stock at JLCPCB (checked 2026-11-29). It is a clocked (APA102-style) protocol: clock + data, no tight timing, high frame rates. Per channel 20 mA per the LCSC listing.
- **Alternatives:**
  - SK9822-EC20 (2020 package, C2909059, about 126,000 in stock) is smaller but dimmer: its LCSC listing gives red 160-320 mcd, against 450-815 mcd for the 5050 SK9822-A.
  - HD107S and APA102-2020 are **out of stock** at JLCPCB.
- **To check in the datasheet before layout:** PWM frequency, how the 5-bit global brightness works (current or PWM), and minimum supply voltage at the end of the cable.
- **Why addressable:** 4 signals to the goggles regardless of LED count, colour per LED, both eyes in one chain, and frame-accurate timing. Brightness at the low end matters for fades; the 5-bit global brightness on top of 8-bit colour gives far more steps than plain 8-bit LEDs.
- **Why 7 per eye:** a hexagonal cluster about 20 mm across fills a 30 mm diffuser evenly.
- **Peak power:** 7 x 60 mA ≈ 0.42 A per eye at full white, 0.84 A for both.
  - **Heat:** firmware limits the *average* power per eye (about 1 W) to keep the eye cups cool. The breadboard tests confirm the figure.

### 4.3 Eye boards
- Round PCB, about 30 mm, 1.6 mm FR-4.
  - 7x SK9822, 100 nF per LED, 10 µF at the input.
  - Pads for the cable in (5V, GND, CI, DI) and a 4-pin JST-SH connector out to the other eye.
- The left board's outputs chain to the right board through a pre-made JST-SH 4-pin cable, so there is no soldering between the eyes.
- The cable from the box is soldered to eight large pads on the left board (one per conductor), with a strain-relief slot. That is the only soldering in the whole build, and it is at the goggles, which you asked for.
- Plug ID: a resistor on the left board from the ID conductor to GND (section 4.4).
- **Optics:** each board sits at the back of a 3D-printed eye cup. A diffuser (opal acrylic disc or thin white print) about 10-15 mm in front of the LEDs gives a uniform field. A divider between the cups keeps the eyes separate for alternating modes. Cups are designed with the enclosure, after the goggle choice and the breadboard optics test.

### 4.4 Goggle cable: slim Cat6 patch cable, RJ45 at the box
- **Construction:** cut a pure-copper slim Cat6 patch cable (28 AWG, about 3.8 mm thick). The factory RJ45 plug stays on the box end, so there is no crimping. The cut end is soldered to the left eye board.
- **Why RJ45:** it latches, survives thousands of insertions, is safe to hot-plug, cables are cheap in any length, and four twisted pairs keep the LED clock clean.
- **Rejected:**
  - USB-C carrying non-USB signals is a hazard when someone plugs a phone into it.
  - TRRS shorts its contacts while plugging in.
  - GX aviation connectors cannot be hot-plugged.

| RJ45 pin | Pair | Signal |
|---|---|---|
| 1 | orange | LED clock |
| 2 | orange | GND |
| 3 | green | LED data |
| 6 | green | GND |
| 4 | blue | +5 V LED |
| 5 | blue | +5 V LED (same as 4) |
| 7 | brown | GND |
| 8 | brown | **ID**: 10 kΩ to GND at the goggles |

**Why this layout:** an Ethernet port joins the two wires of each pair through a transformer winding, which is nearly a short at DC.
- **Power pair:** both power wires sit on one pair at the same potential, as PoE does, so nothing flows through a winding even if power were on.
- **Plug ID:** the box pulls pin 8 up through 10 kΩ to 3.3 V and reads it on an ADC pin.
  - **These goggles** read about 1.65 V.
  - **Ethernet gear** joins pin 8 to pin 7 (GND) through its winding and reads near 0 V.
  - **An open jack** reads 3.3 V.
- **Enable rule:** LED power, and the clock and data buffer, are enabled only while the reading sits in a 1.3-2.0 V window for 100 ms. RJ45 contacts mate in no fixed order, which is what the 100 ms covers.

**Voltage budget.** The SK9822 listing gives 4.5 V minimum supply. Drops between the USB source and the LEDs at 1 A:

| Element | Drop |
|---|---|
| USB-C cable from charger | 0.1-0.3 V |
| Input protection: eFuse rather than polyfuse | about 0.05 V |
| LED load switch (low-resistance type) | about 0.05 V |
| 1.5 m slim cable, 2 supply and 3 return conductors (28 AWG) | about 0.27 V |
| **Total** | **0.5-0.7 V**, so 4.3-4.5 V at the LEDs |

That is marginal at 1 A. Ways to manage it:
- **LED power budget:** firmware caps peak current, default 0.6 A, which gives about 0.35 V of cable and switch drop.
- **Thicker cable:** 26 AWG slim cable cuts the cable drop by a third.
- **Breadboard check:** voltage and colour at the far end at full white (section 6).
- **If it still fails:** carry 9 V from a USB-C PD trigger on the cable and put a small 5 V buck on each eye board.

### 4.5 Audio: PCM5102A → fixed attenuator → TPA6132A2 → 3.5 mm jack
- **DAC:** the PCM5102A needs no configuration bus or master clock. It has a ground-centred output (2.1 V rms full scale) and a soft-mute pin (XSMT).
- **Headphone amp:** a TPA6132A2, ground-referenced with no output capacitors. **This time HPVSS (pin 8) gets its 1 µF to GND**, with 1 µF input capacitors and gain set to -6 dB (G0 = G1 = low).
- **Volume ceiling in hardware:** a resistor divider between DAC and amp sets digital full scale to the loudest level ever wanted, so a firmware fault cannot exceed it.
  - On the breadboard, find the loudest level you would ever want with your headphones and measure it as AC volts across the headphone (V_max).
  - Divider ratio = 2 x V_max / 2.1 V: the amp at -6 dB halves the signal, and 2.1 V rms is the DAC's full scale. Example: V_max = 0.3 V gives a ratio of 0.29.
- **Volume control** is digital, in the sample stream (32-bit I2S, so there is plenty of headroom at low levels).
- **Noise:** the DAC gets its own low-noise LDO from 5 V. LED supply and return currents are routed away from the audio area and join ground only at the USB-C input (section 4.7).

### 4.6 Power: USB-C 5 V only
- **Supply:** a USB-C receptacle with 5.1 kΩ on CC1 and CC2. Any charger or power bank rated 5 V / 2 A or more works. No battery or charger on the board; a power bank gives portability with no extra circuitry.
- **Protection:** input eFuse (current-limited, low resistance) and TVS; ESD protection on USB D+/D-.
- **3.3 V rail:** a buck converter (about 2 A class) for the ESP32.
- **LED rail:** a current-limited load switch (about 1.2 A limit, fault output to a GPIO) from the 5 V input to RJ45 pins 4 and 7.
- **Source detection:** CC1/CC2 voltages go to ADC pins, so firmware can read the source's advertised current (default, 1.5 A or 3 A) and set the LED power budget to match.

### 4.7 Fail dark and silent
If the ESP32 hangs, reboots or is being flashed, the goggles go dark and the headphones go quiet:
- **LED load switch EN:** 100 kΩ pull-down, so no power to the eyes unless firmware asserts it. SK9822s hold their last frame, so the switch is what turns them off.
- **TPA6132A2 EN:** pull-down (the rev 1.1 floating-enable lesson).
- **PCM5102A XSMT:** pull-down (muted).
- **LED buffer output enable:** pulled to the disabled state, so clock and data never drive the LEDs while their rail is off (no back-powering through the data pins). 10 kΩ pull-downs on clock and data at the jack.
- **Hang, not just reset:** a hung ESP32 keeps its outputs driven, so the pull-downs alone do not help. The stimulation loop feeds the ESP32's hardware watchdog (RTC watchdog, about 500 ms timeout). If the loop stops, the chip resets, the pins float and the pull-downs take over.

### 4.8 Controls and feel
- **Knob** (EC11 rotary encoder with push):
  - turn: volume
  - press: start or pause the current session (pause fades out over 2 s; resume fades back in)
  - hold and turn: brightness
  - long press: next preset
- **Status LED:** one small, dim LED by the knob; off during a session.
- **Phone page:** the ESP32 serves it as its own WiFi access point, or joins home WiFi. It has the preset library, live sliders, a session editor (frequency, colour and volume curves over time) and saved sessions.
- **Session shape:** every session fades in over 30-60 s and fades out at the end, then plays a soft chime.

## 5. Main board (for schematic capture)

Size about 60 x 45 mm, 2 layers. All connectors along one edge: USB-C, RJ45 (8P8C **without** magnetics), 3.5 mm stereo jack. The knob goes through the lid.

Proposed ESP32-S3 pin map. Check it against the module datasheet during capture. Avoid GPIO 26-32 (flash), 33-37 (octal PSRAM on R8 modules), 0/3/45/46 (strapping) and 19/20 (USB).

| Function | GPIO | Notes |
|---|---|---|
| I2S BCK / LRCK / DOUT | 4 / 5 / 6 | to PCM5102A (SCK pin tied to GND: internal PLL) |
| DAC XSMT | 7 | pull-down |
| CC1 / CC2 sense | 8 / 9 | ADC1 |
| LED clock / data | 12 / 11 | SPI2 native pins, through a 74AHCT125 (5 V) with 33 Ω series resistors |
| LED load switch EN | 13 | pull-down |
| LED plug ID | 1 | ADC1 (ADC2 is unreliable while WiFi runs); 10 kΩ pull-up to 3.3 V; window 1.3-2.0 V = goggles present |
| LED buffer OE | 16 | pull-up (74AHCT125 OE is active low: pulled up = disabled) |
| LED load switch fault | 10 | open-drain, pull-up |
| Amp EN | 15 | pull-down |
| Encoder A / B / push | 38 / 39 / 40 | |
| Headphone jack detect | 41 | optional |
| Status LED | 48 | |
| UART0 TX/RX | 43 / 44 | test pads only |
| BOOT, RESET | 0, EN | buttons; EN has 10 kΩ + 1 µF |

## 6. Breadboard prototype (before any PCB)

Shopping list (about $60-90):
- ESP32-S3-DevKitC-1 **N16R8**
- PCM5102A I2S DAC module (line out; fine for headphone tests at low volume)
- SK9822 5050 LED strip, 5 V, 60 LEDs/m, 1 m (cut two 7-LED pieces)
- 74AHCT125 (DIP) as the 5 V buffer for clock and data
- **Pure-copper** slim Cat6 patch cable, 2 m, plus an RJ45 screw-terminal breakout
- USB-C breakout for 5 V in; the power bank and charger you will really use
- EC11 encoder; opal acrylic sheet (2-3 mm) or white PETG for diffusers
- The goggles

What the prototype must prove, with pass criteria:

| Test | Pass |
|---|---|
| Brightness and evenness, eyes closed, real diffuser in the real goggles; direct light vs light bounced off a white cup | Field looks uniform; 10 Hz flicker clearly strong at 50 % of maximum |
| Heat: LEDs stuck at full white in a closed cup for 10 min | Cup and lens no more than warm to the touch |
| LED clock and data over the full cut cable | No glitches at 2 MHz; frames clean at 1 kHz |
| Far-end supply: all 14 LEDs at full white, powered through the real USB cable, charger and slim cable | At least 4.5 V at the far eye board; white stays white, blue not visibly weaker |
| Loudest wanted level (for the attenuator) | V_max measured in AC volts across the headphone |
| Audio noise: LEDs at full flicker, audio silent, sensitive headphones | No audible flicker tone or buzz |
| Power: pulsed LED load on the power bank and a laptop port | No brown-out, no source shutdown |
| Sync | Light and isochronic click line up by ear and on a phone slow-motion video |
| Feel | A 20-minute session is pleasant start to finish |

The firmware written for the prototype is the real firmware; the PCB only changes pin numbers.

## 7. From design to order

1. Breadboard prototype passes section 6.
2. Schematic capture in **EasyEDA Pro** (installed on this Mac), from sections 4-5. Main board and eye board are separate projects.
3. **Review gate before ordering:** export the netlist and BOM. Claude checks every pin against the datasheets and every LCSC part number against its value, with the same scripts used on rev 1.1. That review found 5 board faults after manufacture; this time it runs first.
4. Order assembled from JLCPCB: 5 main boards and 10 eye boards (about $50-100).
5. Enclosure and eye cups designed around the real boards, reusing the v11 lessons (pegs plus clips, generous FDM clearances).

## 8. Open questions for the user

- **Goggles:** make and model, or inner dimensions per eye (width x height, depth from lens to face). The eye board diameter and eye cups depend on it.
- **Cable length:** default 1.5 m.
- **Headphones:** wired headphones you already like? The audio output is sized for 16-300 Ω.
- **Phone or knob first:** the default is both; the web page is the full control, the knob covers start, pause, volume and brightness.
