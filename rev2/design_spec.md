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
USB-C 5 V ──┬── input protection ──┬── LED load switch ── RJ45 ══ Cat6 patch ══ jack board ── eye L ── eye R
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
- **Datasheet facts** (OPSCO SK9822-001 rev B/1, 2025-08-13, in `rev2/datasheets/`):
  - Package 5.0 x 5.4 mm, 6 pads. Pin 1 SDI, 2 CKI, 3 GND, 4 VDD, 5 CKO, 6 SDO. Viewed from the top, pin 1 sits at the bottom right, under the chamfered corner.
  - Land pattern: pads 1.8 x 1.2 mm on a 1.6 mm pitch, with 3.4 mm between the inner edges of the two columns. The generic KiCad `LED_RGB_5050-6` has a 1.7 mm pitch and does not match, so the project uses its own footprint.
  - VDD 4.0-5.3 V (typical 5.0 V).
  - Outputs are constant-current sinks at 17 mA per channel (at VDS = 1 V), so one LED draws about 52 mA at full white.
  - The 5-bit global value scales output current; the 8-bit colour values are PWM at 27 kHz. Smooth low-level dimming works as hoped.
  - Clock up to 15 MHz. Frame = 32 zero bits, then 32 bits per LED (3 ones, 5-bit brightness, then blue, green, red, MSB first), then 32 one bits.
  - MSL 5a: the reels need dry storage or baking before reflow (JLC handles this).
- **Why addressable:** 4 signals to the goggles regardless of LED count, colour per LED, both eyes in one chain, and frame-accurate timing. Brightness at the low end matters for fades; the 5-bit global brightness on top of 8-bit colour gives far more steps than plain 8-bit LEDs.
- **Why 7 per eye:** a hexagonal cluster about 20 mm across fills a 30 mm diffuser evenly.
- **Peak power:** 7 x 52 mA ≈ 0.36 A per eye at full white, 0.73 A for both.
  - **Heat:** firmware limits the *average* LED power per eye, to keep the eye cups cool, and the pods are vented. **Default 0.5 W per eye** (about 100 mA at 5 V, roughly a quarter of full white), and 1 W is the highest the setting allows. The first-article heat test (section 6) decides whether the default can rise. Flicker at 50 % duty already halves the average.

### 4.3 Eye boards
- Round PCB, 34 mm, 4 layers (signals, GND plane, +5V plane, signals), 1.6 mm FR-4. 34 mm is the smallest that clears the edge connectors around a 7.6 mm-pitch LED cluster.
  - 7x SK9822, 100 nF per LED, 10 µF at the input.
  - 0 Ω links in the clock and data inputs, plus unfitted footprints for an RC termination on each (100 Ω + 100 pF), so ringing on the long cable can be fixed in the BOM.
  - Two 4-pin JST-SH connectors (5V, GND, clock, data): **IN** to the first LED, and **OUT** from the last LED's clock and data outputs.
- **One board design for both eyes.** Chain: jack board OUT → left eye IN, left eye OUT → right eye IN, using pre-made JST-SH 4-pin cables wired pin 1 to pin 1. The right eye's OUT is unused.

### 4.3a Jack board (goggle end)
- **No soldering anywhere in the build** (user decision, 2026-11-29): the box cable is an ordinary slim Cat6 patch cable with a plug on each end, so it is also replaceable off the shelf.
- A small board that clips to the goggle frame or strap at the temple, so the eye pods stay small and light. Built 2026-11-29 (`rev2/jack/`, `tools/make_board.sh jack`): 28 x 22.2 mm, 4 layers on the eye-board stackup (L2 GND, L3 +5V), single-sided assembly. Through-hole pins join the inner planes through thermal spokes so they solder well (decision for all boards); vias and SMD pads join solidly. It carries:
  - RJ45 jack: Ckmtw R-RJ45R08P-A004, LCSC C385834 (JLC extended part, through-hole assembly), 8P8C, right angle, unshielded, no magnetics, no LEDs, tab up; about 71,000 in stock at LCSC (2026-11-29; JLC assembly stock not checked). The opening sits on the bottom board edge, with the face 0.4 mm proud of it as drawn.
  - 10 kΩ from pin 8 (ID) to GND: the plug ID (section 4.4).
  - 10 µF bulk capacitor, and an ESD array (USBLC6-2SC6, C7519) on clock and data with its VBUS pin on +5V and 100 nF beside it, because this end is handled while unplugged.
  - JST-SH 4-pin OUT to the left eye on the top edge, same pin map as the eye boards (1 GND, 2 CLK, 3 DATA, 4 +5V), and two M2 mounting holes beside the jack.
- **RJ45 footprint** (`lib/rev2.pretty/RJ45_Ckmtw_R-RJ45R08P-A004.kicad_mod`): geometry from the maker's drawing (`datasheets/RJ45_C385834.pdf`): pitch 1.02 mm, rows 1.78 mm apart, near row 2.54 mm and far row 4.32 mm behind the pegs, pegs 12.70 mm apart, board edge 4.80 mm in front of the pegs. The drawing has no pin numbers. Three sources agree that pin 1 is in the near row, on the right when looking into the opening (odd pins in the near row):
  - the LCSC/EasyEDA footprint for C385834 (pads match to 0.0001 mm);
  - KiCad's tab-up Connfly DS1128-09 footprint, which has the same grid;
  - the T568 rule that pin 1 is on the right looking into a tab-up jack.
  The footprint origin and orientation match the EasyEDA one, so the CPL rotation for J1 should be 0. Peg holes are 3.30 mm (drawing 3.25, EasyEDA 3.40).
- **Decision:** the main board uses the same jack (C385834) and the same footprint. With a straight-through patch cable, a numbering error would then cancel end to end; pins 4 and 5 (both +5 V) are symmetric anyway.
- The extra JST hop adds about 0.07 V of drop at full white (two 28-30 AWG wires, about 15 cm).
- **Optics:** each board sits at the back of a 3D-printed eye cup. A diffuser (opal acrylic disc or thin white print) about 10-15 mm in front of the LEDs gives a uniform field. A divider between the cups keeps the eyes separate for alternating modes. Cups are designed with the enclosure, around the real boards and the X400-style goggles; the diffuser distance is tuned on the first article with printed spacers.

### 4.4 Goggle cable: slim Cat6 patch cable, RJ45 at the box
- **Construction:** a stock pure-copper slim Cat6 patch cable (28 AWG, about 3.8 mm thick), plugs on both ends, uncut: box jack to jack board.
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

**Voltage budget.** The datasheet gives VDD 4.0-5.3 V. The outputs are constant-current, so colour holds as long as each LED keeps about 1 V across its driver: blue (Vf about 3.2 V) needs roughly 4.2 V for full current. Drops between the USB source and the far eye board at full white on both eyes (0.73 A of LEDs, about 1.1 A through the USB cable once the ESP32 is counted):

| Element | Drop |
|---|---|
| USB-C cable from charger (at 1.1 A) | 0.15-0.35 V |
| Input eFuse and LED load switch (about 50 mΩ each) | about 0.1 V |
| 1.5 m slim cable, 2 supply and 3 return conductors (28 AWG, 0.27 Ω loop) | about 0.2 V |
| JST-SH link from jack board to left eye (0.73 A) | about 0.07 V |
| JST-SH link from left to right eye (0.36 A) | about 0.03 V |
| **Total** | **0.55-0.75 V** |

| Source voltage | Far eye at full white |
|---|---|
| 5.05 V (typical charger) | about 4.6 V |
| 4.75 V (USB minimum) with a poor cable | about 4.0 V |

**Decision (2026-11-29): 5 V on the cable, no 9 V path.** Even the worst case reaches the 4.0 V minimum, only blue dims there, and the firmware's 0.6 A default cap keeps it about 0.1 V higher. A 9 V PD path would add a PD sink, a buck on each eye board and a failure mode that puts 9 V on the LEDs next to the eyes. On a 5 V-only source its eye-board bucks would sit in dropout and do slightly worse than 5 V direct. Margin comes instead from:
- **Firmware power budget:** the box measures VBUS under load (ADC divider) and knows the cable resistance, so it estimates the far-end voltage and caps LED current to keep it at or above 4.3 V. The default cap is 0.6 A.
- **Low-resistance parts** on the LED path (eFuse, load switch, wide copper).
- **Upper limit:** a USB-C source may supply up to 5.5 V. USB PD defines vSafe5V as 4.75-5.5 V, and the USB Type-C specification allows a source's VBUS up to 5.5 V at light loads. Both figures come from secondary sources (a search excerpt of the Type-C R1.4 text and a forum quote of the PD table); the specifications themselves were not opened. The SK9822's only usable limit is VDD 5.3 V (maximum operating). Its absolute-maximum row is garbled ("-0.3~VDD+0.3") and gives no figure, so the design does not count on headroom above 5.3 V. A dark LED string on a 5.5 V charger would exceed it, so **the main board needs an LED-rail limit**.
  - **Decision (user, 2026-11-29): cut-off**, the simpler option. The LED load switch gets overvoltage lockout at about 5.3 V, so the LEDs never see more. The trade-off: on a charger whose output sits above the trip point, the switch stays open, and the goggles give no light while sound still works. Most chargers sit at 5.0-5.2 V, so this should be rare.
  - When it happens, the firmware (which reads VBUS) says so on the phone page and blinks the status LED, so a dark session is never a mystery.
  - Part selection (step 3) picks the trip point with its tolerance so that the lowest trip stays above about 5.25 V; otherwise ordinary 5.2 V chargers could trip it.
  - Rejected: a clamp or regulator (works on every charger, but more parts and heat at full load).

### 4.5 Audio: PCM5102A → fixed attenuator → TPA6132A2 → 3.5 mm jack
- **DAC:** the PCM5102A needs no configuration bus or master clock. It has a ground-centred output (2.1 V rms full scale) and a soft-mute pin (XSMT).
- **Headphone amp:** a TPA6132A2, ground-referenced with no output capacitors. **This time HPVSS (pin 8) gets its 1 µF to GND**, with 1 µF input capacitors and gain set to -6 dB (G0 = G1 = low).
- **Volume ceiling in hardware:** a resistor divider between DAC and amp sets digital full scale to the loudest level ever wanted, so a firmware fault cannot exceed it.
  - V_max is the loudest level ever wanted, in AC volts rms across the headphone.
  - Divider ratio = 2 x V_max / 2.1 V: the amp at -6 dB halves the signal, and 2.1 V rms is the DAC's full scale.
  - **Decision (user, 2026-11-29): studio monitor headphones. V_max = 0.15 V rms, ratio 0.14.** Studio monitors span roughly 102-118 dB SPL per volt. Manufacturer ratings, quoted from memory and not re-checked: Beyerdynamic DT 770 PRO 250 Ω about 96 dB/mW (about 102 dB/V); Audio-Technica ATH-M50x 38 Ω about 99 dB/mW (about 113 dB/V); Sony MDR-7506 63 Ω about 106 dB/mW (about 118 dB/V). At 0.15 V that gives about 86, 96 and 101 dB SPL at full digital volume. Meditation listening sits far below that, and the ceiling only has to stop a firmware fault from going louder.
  - If the user names the exact model, the ratio is a BOM-only change. The divider has footprints for 0.45 V, 0.15 V and 0.045 V.
  - Background, why one ceiling cannot suit the whole 16-300 Ω range (sensitivity spans about 40 dB):
    - **Insensitive example:** the Sennheiser HD 600 (300 Ω) gives 97 dB SPL at 1 V rms (Sennheiser product page). V_max = 0.45 V rms (ratio 0.43) reaches about 90 dB SPL on it.
    - **Sensitive example:** in-ear monitors and earbuds are commonly 110-125 dB SPL/mW at 16-32 Ω (typical figures, not from one source). At 0.45 V they would be 20-30 dB too loud, so the hardware ceiling would no longer protect against a firmware fault.
    - **Low option:** V_max = 0.045 V rms (-20 dB, ratio 0.043) suits sensitive headphones but leaves an HD 600 at about 70 dB SPL.
  - **Firmware** starts at a low volume (-30 dB of its range).
  - **Amp limit:** the TPA6132A2 delivers 25 mW into 16 Ω (0.63 V rms) and 1.1 V rms into 100 Ω or more, independent of supply voltage (datasheet 6.6). All three options sit below that.
- **Volume control** is digital, in the sample stream (32-bit I2S, so there is plenty of headroom at low levels).
- **Noise:** the DAC gets its own low-noise LDO from 5 V. LED supply and return currents are routed away from the audio area and join ground only at the USB-C input (section 4.7).

### 4.6 Power: USB-C 5 V only
- **Supply:** a USB-C receptacle with 5.1 kΩ on CC1 and CC2. Any charger or power bank rated 5 V / 2 A or more works. No battery or charger on the board; a power bank gives portability with no extra circuitry.
- **Protection:** input eFuse (current-limited, low resistance) and TVS; ESD protection on USB D+/D-.
- **3.3 V rail:** a buck converter (about 2 A class) for the ESP32.
- **LED rail:** a current-limited load switch (about 1.2 A limit, fault output to a GPIO) from the 5 V input to RJ45 pins 4 and 5.
- **Source detection:** CC1/CC2 voltages go to ADC pins, so firmware can read the source's advertised current (default, 1.5 A or 3 A) and set the LED power budget to match.

### 4.7 Fail dark and silent
If the ESP32 hangs, reboots or is being flashed, the goggles go dark and the headphones go quiet:
- **LED load switch EN:** 100 kΩ pull-down, so no power to the eyes unless firmware asserts it. SK9822s hold their last frame, so the switch is what turns them off.
- **TPA6132A2 EN:** pull-down (the rev 1.1 floating-enable lesson).
- **PCM5102A XSMT:** pull-down (muted).
- **LED buffer output enable:** pulled to the disabled state, so clock and data never drive the LEDs while their rail is off (no back-powering through the data pins). 10 kΩ pull-downs on clock and data at the main board's RJ45 (the jack board has none).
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

Size about 60 x 45 mm, 4 layers with a solid ground plane. All connectors along one edge: USB-C, RJ45 (8P8C **without** magnetics), 3.5 mm stereo jack. The knob goes through the lid.

Proposed ESP32-S3 pin map. Check it against the module datasheet during capture. Avoid GPIO 26-32 (flash), 33-37 (octal PSRAM on R8 modules), 0/3/45/46 (strapping) and 19/20 (USB).

| Function | GPIO | Notes |
|---|---|---|
| I2S BCK / LRCK / DOUT | 4 / 5 / 6 | to PCM5102A (SCK pin tied to GND: internal PLL) |
| DAC XSMT | 7 | pull-down |
| CC1 / CC2 sense | 8 / 9 | ADC1 |
| VBUS sense | 2 | ADC1; divider from 5 V for the LED power budget (section 4.4) |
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

## 6. First-article tests

There is no breadboard (user decision, 2026-11-29). The first JLC order of 5 main boards and 10 eye boards is the test article, and the design carries margin and option footprints so that fixes are BOM or firmware changes. What the first article must prove, with pass criteria:

| Test | Pass |
|---|---|
| Brightness and evenness, eyes closed, real diffuser in the real goggles; direct light vs light bounced off a white cup | Field looks uniform; 10 Hz flicker clearly strong at 50 % of maximum |
| Heat: LEDs stuck at full white in a closed cup for 10 min | Cup and lens no more than warm to the touch |
| LED clock and data over the full cut cable | No glitches at 2 MHz; frames clean at 1 kHz |
| Far-end supply: all 14 LEDs at full white, powered through the real USB cable, charger and slim cable | At least 4.3 V at the far eye board at the firmware's default cap; white stays white, blue not visibly weaker |
| Loudest wanted level (attenuator option chosen in section 4.5) | Full digital volume is loud but not painful on the user's headphones |
| Audio noise: LEDs at full flicker, audio silent, sensitive headphones | No audible flicker tone or buzz |
| Power: pulsed LED load on the power bank and a laptop port | No brown-out, no source shutdown |
| Sync | Light and isochronic click line up by ear and on a phone slow-motion video |
| Feel | A 20-minute session is pleasant start to finish |

## 7. From design to order

The steps are in `rev2/PLAN.md`: boards drawn by script in KiCad from `rev2/netlist.csv`, checked pin by pin against datasheets and against the finished layout, then uploaded to JLCPCB. Enclosure and eye cups follow, designed around the real boards and reusing the v11 lessons (pegs plus clips, generous FDM clearances).

## 8. Open questions for the user

- **Phone or knob first:** the default is both; the web page is the full control, the knob covers start, pause, volume and brightness.
- **Headphone model** (optional): naming it lets the attenuator ratio be tuned in the BOM (section 4.5).

Settled: generic X400-style goggles for the first article; 1.5 m cable. Decided 2026-11-29:
- LED-rail limit: cut-off (section 4.4).
- Headphones: studio monitors, V_max 0.15 V (section 4.5).
- Jack board: its own JLC order with its own BOM and CPL, not panelised with the eye boards. Check on the order page whether JLC Economic PCBA takes 4-layer boards, and its rule for the RJ45 overhanging the edge.
