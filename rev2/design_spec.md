# Rev 2 design spec: light-and-sound goggles

Status, 2026-12-24: boards, enclosures and a first firmware version exist as files. Nothing has been ordered, printed or tested on hardware. Rev 1.1 (the dsPIC board) is retired; nothing from it carries over except lessons.

## 1. Goal

A device that uses synchronised flicker light and sound to bring on deep meditative states and closed-eye visual hallucinations, and that is pleasant to use:
- quiet when idle
- no clicks or harsh edges
- sessions that fade in and out
- one knob for the common actions, plus a phone page for everything else
- packs away: goggles and cable unplug from the box

The goggles connect to a small control box through a removable cable that plugs in at both ends. Headphones plug into the box.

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
            │                      └── audio LDO ── PCM5100A DAC ── attenuator ── TPA6138A2 ── 3.5 mm jack
            └── USB data ── ESP32-S3 native USB (flashing, logs)
                              knob (rotary encoder + push), status LED
```

What changed from rev 1.1, and why:

| Rev 1.1 | Rev 2 | Why |
|---|---|---|
| dsPIC + ESP32, UART link | ESP32-S3 only | One firmware and one toolchain. Sync comes for free. No PICkit or MPLAB |
| PWM audio through RC filter and digital pots | I2S DAC (PCM5100A) | Clean 24-bit sine and noise; volume in software |
| 6 LED channels, NPN switches, 8-wire harness | Addressable clocked RGB LEDs on small eye boards | 4 signals to the goggles; per-LED colour; smooth dimming; no LED drivers on the main board |
| Wall adapter 7.5-9 V, linear regulators | USB-C 5 V; buck for 3.3 V | Any phone charger or power bank works; little heat |
| Headers, Dupont harness, panel plate | All connectors on the board edge | No internal wiring; the enclosure is just a shell |
| PICkit + USB-UART adapter | USB-C native USB on the S3 | Flash with one cable; then over WiFi |

## 4. Key decisions

### 4.1 Controller: ESP32-S3-WROOM-1-N16R8
- 16 MB flash holds the web UI, presets and a few ambient sound beds; the 8 MB PSRAM is spare (the first firmware does not use it).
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
- **Optics:** each board sits at the front of a 3D-printed eye pod, LEDs facing the eye, with a 1.0 mm white PETG diffuser in the pod's rear end, 10, 12.5 or 15 mm from the LED tops (three cup prints; spec 6 picks one). The goggle lens pops out and the space behind it is under 20 mm (user, 2026-11-29), so a printed plate replaces the lens and the pods sit in front of it, with only the diffuser end (about 1.4 mm) reaching inside. The two pods are separate opaque cups, which keeps the eyes apart for alternating modes. Design: `rev2/enclosure/` (step 8).

### 4.4 Goggle cable: slim Cat6 patch cable, RJ45 at the box
- **Construction:** a stock pure-copper slim Cat6 patch cable (28 AWG, about 3.8 mm thick), plugs on both ends, uncut: box jack to jack board.
- **Why RJ45:** it latches, survives thousands of insertions, is safe to hot-plug, cables are cheap in any length, and four twisted pairs keep the LED clock clean.
- **Rejected:**
  - USB-C carrying non-USB signals is a hazard when someone plugs a phone into it.
  - Reconsidered 2026-11-29 for size (USB-C would make the jack board and box smaller). Kept RJ45 (user: box size does not matter). A USB 2.0 C cable has one twisted pair for both clock and data, so they would couple; RJ45 gives each signal its own pair with ground.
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
  - **Decision (user, 2026-11-29): cut-off**, the simpler option. The LED load switch gets overvoltage lockout at about 5.3 V (the exact band, 5.25-5.45 V, and the firmware cut-off that covers its top are below). The trade-off: on a charger whose output sits above the trip point, the switch stays open, and the goggles give no light while sound still works. Most chargers sit at 5.0-5.2 V, so this should be rare.
  - When it happens, the firmware (which reads VBUS) says so on the phone page and blinks the status LED, so a dark session is never a mystery.
  - Part selection (step 3) picks the trip point with its tolerance so that the lowest trip stays above about 5.25 V; otherwise ordinary 5.2 V chargers could trip it.
  - Rejected: a clamp or regulator (works on every charger, but more parts and heat at full load).
  - **Part and band (step 3, user decision 2026-11-29):** TPS259470ARPWR eFuse (C3662799) as the LED switch. Its OVLO pin trips at 1.183-1.223 V (`TPS25947.pdf` p9), so no divider can hold exactly 5.3 V. The user chose the band 5.25-5.45 V plus a firmware cut-off:
    - Divider 34.8 kΩ / 10.1 kΩ, both 0.1 %: nominal 5.33 V, worst case 5.25-5.45 V. No 5.2 V charger trips it. On a rare charger between 5.30 and 5.45 V the hardware lets the LEDs see up to 0.15 V over the SK9822 rating, so **firmware turns the LEDs off when VBUS_SENSE reads above 5.30 V**; the hardware only catches what firmware misses.
    - **Hysteresis:** the falling threshold is 1.09 V, so after a trip the switch stays off until +5V drops below about 4.9 V, which in practice means unplugging. A plug-in spike could therefore keep the LEDs off for the whole session, so the OVLO pin has 100 nF across its divider (0.8 ms), and the input eFuse already clamps spikes at 5.7 V.
    - **Reporting:** the FLT pin does not assert on OVLO (Table 7-3, p38). AUXOFF does go low on OVLO, and also while EN is low or inrush is running (p38-39), so AUXOFF, pulled up to 3.3 V, is the LED rail-good signal `LED_PG` on IO41. Firmware enables the clock and data buffer only while `LED_PG` is high, and shows the cut-off on the phone page when EN is high but `LED_PG` stays low.
  - Current limit 1.22 A (R_ILM 2.74 kΩ, `ILIM = 3334 / R_ILM`, p30); soft start 4.7 nF (0.43 V/ms); an unfitted ITIMER capacitor footprint can add overcurrent blanking if LED current peaks ever trip the limit.

### 4.5 Audio: PCM5100A → fixed attenuator → TPA6138A2 → 3.5 mm jack
- **DAC:** the PCM5100A needs no configuration bus or master clock. It has a ground-centred output (2.1 V rms full scale) and a soft-mute pin (XSMT).
- **Headphone amp (user decision, 2026-11-29): TPA6138A2PWR** (LCSC C183097, 3,092 in JLC stock). JLC had only 2 TPA6132A2 (C2863070; the RTER reel C69901 at 0), too few for 5 boards.
  - Also TI DirectPath: ground-referenced outputs with no output capacitors, 40 mW into 32 Ω, 3.0-3.6 V supply (it runs from the audio LDO), active-low Mute pin.
  - TSSOP-14 with no thermal pad, so the WQFN footprint risk goes away.
  - Gain is set by resistors (Rfb/Rin, ±1 to ±10 V/V, `tpa6138a2.pdf` p11 table 1). It runs at -1 V/V (10 kΩ / 10 kΩ), single-ended, with the + inputs grounded and 2.2 µF input capacitors (7 Hz corner).
  - Charge-pump flying capacitor 1 µF and VSS capacitor 1 µF (p13), 2.2 µF on VDD within 5 mm (p14).
  - UVP pin: a divider from +5V (10k/4.7k, changed 2026-12-23 from 100k/47k) mutes the amp below about 3.85 V, before the rails collapse, for a pop-free power-off. The pin sources about 6 µA (`tpa6138a2.pdf` section 9.4.3), so the divider must be low resistance.
- **Volume ceiling in hardware:** a resistor divider between DAC and amp sets digital full scale to the loudest level ever wanted, so a firmware fault cannot exceed it.
  - V_max is the loudest level ever wanted, in AC volts rms across the headphone.
  - Circuit per channel: DAC out → 10 kΩ → node → R_bottom to GND (with 2.2 nF C0G across it) → 2.2 µF → Rin 10 kΩ → amp. Rin loads the node, so the ratio is (R_bottom ∥ 10k) / (10k + R_bottom ∥ 10k), and the amp gain is 1.
  - The 2.2 nF and the node's 1.53 kΩ source resistance (10k, 2.2k and Rin in parallel) give a 47 kHz low-pass, which replaces the DAC's recommended 470 Ω / 2.2 nF output filter.
  - **Headphones (user, 2026-12-23): Sennheiser HD 6XX**, 300 Ω, 103 dB SPL at 1 V rms (Sennheiser support page). V_max = 0.32 V rms: R27/R31 = 2.2 kΩ gives 2.1 V x 0.153 = 0.321 V, about 93 dB SPL at full digital volume. The value was chosen from the headphone model, not by listening. It replaces 820 Ω (0.148 V, about 86 dB on this model).
  - The same setting on a sensitive headphone is much louder: about 108 dB SPL on a Sony MDR-7506. Start at a low volume with any other headphone.
  - Other ceilings are a change to R27 and R31 only: 3.9 kΩ gives 0.46 V (about 96 dB SPL on the HD 6XX), 820 Ω 0.148 V, 220 Ω 0.045 V. The dB figures are for a full-scale sine; a mix of tone and noise or music plays quieter.
  - Background, why one ceiling cannot suit the whole 16-300 Ω range (sensitivity spans about 40 dB):
    - **Insensitive example:** the Sennheiser HD 600 (300 Ω) gives 97 dB SPL at 1 V rms (Sennheiser product page). V_max = 0.45 V rms (ratio 0.43) reaches about 90 dB SPL on it.
    - **Sensitive example:** in-ear monitors and earbuds are commonly 110-125 dB SPL/mW at 16-32 Ω (typical figures, not from one source). At 0.45 V they would be 20-30 dB too loud, so the hardware ceiling would no longer protect against a firmware fault.
    - **Low option:** V_max = 0.045 V rms (-20 dB, ratio 0.043) suits sensitive headphones but leaves an HD 600 at about 70 dB SPL.
  - **Firmware** starts at a low volume (-30 dB of its range).
  - **Amp limit:** the TPA6138A2 swings 3.1 V to -3.05 V at 3.3 V (`tpa6138a2.pdf` p5), about 2.1 V rms, and has a 50 mA current limit. All three options sit far below that.
- **Volume control** is digital, in the sample stream (32-bit I2S, so there is plenty of headroom at low levels).
- **Noise:** the DAC's analog and charge-pump supplies and the amp get their own low-noise LDO (LP5907-3.3) from 5 V; the DAC's digital supply is the 3.3 V buck, which also sets its I/O level. The LP5907 allows at most 10 µF on its output (`lp5907.pdf` p6), so the DAC's AVDD and CPVDD get 2.2 µF each instead of the 10 µF in its figure 33; the +3V3A rail totals 7.8 µF. LED supply and return currents are routed away from the audio area and join ground only at the USB-C input (section 4.7).

### 4.6 Power: USB-C 5 V only
- **Supply:** a USB-C receptacle with 5.1 kΩ on CC1 and CC2. Any charger or power bank rated 5 V / 2 A or more works. No battery or charger on the board; a power bank gives portability with no extra circuitry.
- **Protection:** SMF5.0A TVS on VBUS, then a TPS259472ARPWR input eFuse (C3662789): OVCSEL open clamps the output at 5.25-6.2 V (5.7 V typical), current limit 2.5 A (1.33 kΩ), UVLO 4.28 V (100k/39k), soft start 4.7 nF. USBLC6-2SC6 on USB D+/D-.
- **3.3 V rail:** TLV62569DBVR buck (2 A, C141836), 2.2 µH (Sunlord SWPA4020S2R2MT) and 22 µF, the standard LC pair in `tlv62569.pdf` p9 table 4; feedback 453k/100k gives 3.32 V.
- **LED rail:** the TPS259470A eFuse of section 4.4 from +5V to RJ45 pins 4 and 5.
- **Source detection:** CC1/CC2 voltages go to ADC pins through 100 kΩ (100 nF at the pin), so firmware can read the source's advertised current (default, 1.5 A or 3 A) and set the LED power budget to match. The resistors matter: before VBUS is up the ESP32 is unpowered, and its clamp diodes would hold CC near 0.6 V, which a source reads as Ra rather than Rd and may never turn VBUS on.

### 4.7 Fail dark and silent
If the ESP32 hangs, reboots or is being flashed, the goggles go dark and the headphones go quiet:
- **LED load switch EN:** 100 kΩ pull-down, so no power to the eyes unless firmware asserts it. SK9822s hold their last frame, so the switch is what turns them off.
- **TPA6138A2 Mute (active low):** pull-down (the rev 1.1 floating-enable lesson).
- **PCM5100A XSMT:** pull-down (muted).
- **LED buffer output enable:** pulled to the disabled state, so clock and data never drive the LEDs while their rail is off (no back-powering through the data pins). Firmware enables it only while `LED_PG` (section 4.4) is high, and drops it as soon as `LED_PG` falls. 10 kΩ pull-downs on clock and data at the main board's RJ45 (the jack board has none).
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

Size 70 x 50 mm as built (step 5; the step-3 estimate was 60 x 45), 4 layers with solid GND and +3V3 planes. All connectors along one edge: USB-C, RJ45 (8P8C **without** magnetics), 3.5 mm stereo jack. The knob goes through the lid. Layout and positions: "Main board layout" below.

The netlist is `rev2/main/netlist.csv`, generated by `rev2/main/gen_netlist.py` (never edited by hand; `tools/check_netlist.py` fails if the two differ). It has one row per pin, 105 parts (100 fitted), with the datasheet page for each part. The ESP32-S3 pin map, checked against `ESP32-S3-WROOM-1.pdf` p11-12 table 3-1 (GPIO 26-32 flash, 33-37 octal PSRAM, 0/3/45/46 straps and 19/20 USB avoided; IO35-37 and the straps IO3/45/46 are left open):

| Function | GPIO (module pin) | Notes |
|---|---|---|
| I2S BCK / LRCK / DOUT | 4 / 5 / 6 (4/5/6) | to PCM5100A; its SCK pin is grounded (internal PLL) |
| DAC XSMT | 7 (7) | 100k pull-down |
| CC1 / CC2 sense | 8 / 9 (12/17) | ADC1, through 100 kΩ (section 4.6) |
| VBUS sense | 2 (38) | ADC1; 100k/39k from +5V (5.3 V reads 1.49 V, 5.5 V reads 1.54 V; stays inside the ADC range calibrated to ±10 mV) |
| LED clock / data | 12 / 11 (20/19) | SPI2 native pins, through a 74AHCT125 at 5 V with 33 Ω series resistors |
| LED switch EN | 13 (21) | 100k pull-down |
| LED plug ID | 1 (39) | ADC1; 10 kΩ pull-up to 3.3 V at the jack, 1 kΩ series, 100 nF |
| LED buffer OE | 16 (9) | 10k pull-up (74AHCT125 OE is active low: pulled up = disabled) |
| LED switch fault | 10 (18) | FLT, open-drain, 10k pull-up |
| LED rail good | 41 (34) | AUXOFF, open-drain, 10k pull-up (section 4.4) |
| Amp enable | 15 (8) | TPA6138A2 Mute, active low; 100k pull-down |
| Encoder A / B / push | 38 / 39 / 40 (31/32/33) | 10k pull-ups, 10 nF debounce |
| Status LED | 48 (25) | red 0603, 1 kΩ (about 1.3 mA, dim) |
| UART0 TX/RX | 43 / 44 (37/36) | test pads only |
| Expansion I2C SDA / SCL | 21 / 47 (23/24) | 4.7k pull-ups; socket J4 |
| BOOT, RESET | 0, EN | buttons; EN has 10 kΩ + 1 µF, IO0 a 10 kΩ pull-up |

**Expansion socket J4** (2026-12-23). JST-SH, 4 pins, right edge, for an I2C sensor such as a pulse sensor. Qwiic / STEMMA QT order: 1 GND, 2 +3V3, 3 SDA, 4 SCL. 3.3 V only. Pin 1 is at the same physical end as on SparkFun's Qwiic footprint (compared 2026-12-23). U11 protects the lines and C42 (1 µF) sits on the supply. **The eye cables use the same connector with a different pinout (pin 4 is +5V). Never connect an eye board or eye cable to J4.**

**Headphone ESD** (2026-12-23). D3/D4 at J3 are bidirectional, because the headphone signal swings below ground. Footprint: KiCad `D_SOD-882`; its 0.4 x 0.7 mm pads at 0.7 mm pitch match the Nexperia PESD5V0S1BL data sheet (v.6, fig. 10).

**Test pads** (bare 1 mm, nothing fitted). TP3, TP5 and TP7 had no room for a printed label.

| Pad | Net | Label | Where (mm from the board's top left) |
|---|---|---|---|
| TP1 | UART_TX | TX | 39.1, 12.3 |
| TP2 | UART_RX | RX | 39.1, 17.6 |
| TP3 | GND | none | 14.4, 11.5 |
| TP4 | +5V | 5V | 41.4, 31.0 |
| TP5 | +5V_LED | none | 43.3, 33.6 |
| TP6 | +3V3 | 3V3 | 19.8, 29.5 |
| TP7 | +3V3A | none | 8.2, 34.9 |
| TP8 | HP_L | L | 11.1, 35.8 |
| TP9 | HP_R | R | 1.6, 41.2 |

Headphone jack detect was dropped: the chosen jack has no switch contact.

**Parts and stock** (JLCPCB parts library, 2026-11-29). Every part is stocked at JLC; none is a `C9900…` listing.
- **The ESP32 module is a "Standard PCBA only" part, so the main board is a Standard PCBA order** (the Economic question applies to the eye and jack boards only).
- Through-hole parts assembled by JLC: RJ45 C385834 (99,351) and encoder C255515 (267).

| Ref | Part | LCSC | JLC stock | Type |
|---|---|---|---|---|
| U5 | ESP32-S3-WROOM-1-N16R8 | C2913202 | 29,169 | extended, Standard only |
| J1 | HRO TYPE-C-31-M-12 | C165948 | 387,721 | extended |
| D1 | SMF5.0A (MDD) | C193402 | 426,427 | extended |
| U1, U7, U11 | USBLC6-2SC6 | C7519 | 46,730 | extended |
| U2 | TPS259472ARPWR (input eFuse) | C3662789 | 6,738 | extended |
| U3 | TPS259470ARPWR (LED switch) | C3662799 | 3,557 | extended |
| U4 | TLV62569DBVR | C141836 | 423,902 | extended |
| L1 | Sunlord SWPA4020S2R2MT 2.2 µH | C83423 | 12,032 | extended |
| U8 | LP5907MFX-3.3/NOPB | C80670 | 4,194 | extended |
| U9 | PCM5100APWR (was PCM5102APWR C107671, out of stock 2026-12-22) | C131154 | 880 (2026-12-23) | extended |
| U10 | TPA6138A2PWR | C183097 | 3,092 | extended |
| U6 | SN74AHCT125PWR | C36365 | **6** (2026-12-23) | extended; fallback 74HCT125PW,118 C131316 |
| J2 | Ckmtw R-RJ45R08P-A004 | C385834 | 99,351 | extended, THT |
| J3 | Hroparts PJ-320D-4A (TRRS) | C95562 | 2,933 | extended |
| SW3 | Alps EC11E18244A5 (36 detents, 18 pulses, push switch) | C255515 | 267 | extended, THT |
| SW1, SW2 | XKB TS-1187A-B-A-B | C318884 | 603,063 | basic |
| D2 | KENTO KT-0603R red | C2286 | 8,350,928 | basic |
| D3, D4 | Nexperia PESD5V0S1BL (headphone ESD, bidirectional) | C84374 | 113,298 (2026-12-23) | extended |
| J4 | JST SM04B-SRSS-TB (expansion socket) | C160404 | 56,026 (2026-12-23) | extended |
| R7, R8 | 34.8 kΩ / 10.1 kΩ 0.1 % (OVLO) | C2692902 / C4353204 | 29,731 / 9,927 | extended |

Other passives are JLC basic parts where one exists, otherwise extended parts with stock above 10,000 (the 1.33 kΩ C423242 has 11,525). The values and C-numbers are in the generator.

**3.5 mm jack J3 pinout** (step 4, 2026-11-29). The maker's drawing numbers the pads 1-4 and never names tip, ring or sleeve. Mapping: **1 = S, 2 = T, 3 = R1, 4 = R2.** Evidence:
- **Plug depth (settles pads 2-4).** The drawing puts pads 4/3/2 at 3.20/6.20/10.20 mm behind the body front, so 5.2/8.2/12.2 mm behind the barrel face (the barrel is 2.00 mm). A 14 mm TRRS plug (Same Sky SP-3544 drawing, `rev2/datasheets/SameSky_SP-3544_TRRS_plug.pdf` p2) has the tip at 0-4.8 mm from its end, R1 at 5.5-7.8, R2 at 8.5-10.8 and the sleeve at 11.5-14. With the plug fully in, those pads face plug positions 8.8/5.8/1.8 mm: R2, R1 and tip. The 3.00 mm pitch from pad 4 to pad 3 equals the plug's R2-to-R1 pitch. On pad centres alone, pads 3 and 4 sit only 0.3 mm inside their bands; the order and the pitch are the strong part.
- **The depth check cannot tell pad 1 from pad 2.** Pad 1, on the far side at 11.30 mm, faces plug position 0.7 mm, also in the tip band. A 1/2 swap would be fatal: HP_L on the sleeve contact, shorted to GND by a TRS plug's sleeve.
- **The drawing's own schematic settles pad 1.** Contacts 4, 3 and 2 are drawn at increasing distance from the bar of pin 1, and the depth check shows that is their order going in from the mouth. So the bar is the mouth end, and the conductor at the mouth is the sleeve: pad 1 = S. Its leg comes out at the rear. The 3-pole PJ-320D-B drops pin 4 (R2), as expected.
- **KiCad's footprint** names the pads at the drawing's positions S/T/R1/R2.
- **Not evidence:** the EasyEDA footprint for C95562 confirms the pad numbers and positions only. A user-made part found by web search (flux.ai) lists 1 = S, 2 = R1, 3 = R2, 4 = T. Its pads 2-4 contradict the depth check, because a tip contact 5 mm inside the mouth would sit on the plug's R2 band.
- **Stakes:** R2 and S are both GND, so an R2/S swap does nothing, and an L/R swap can be fixed in firmware. Fatal cases: tip on pad 4 (ruled out by depth) or pads 1 and 2 swapped (ruled out by the schematic only). First-article check in section 6: before enabling the amp, continuity from plug tip to HP_L and from sleeve to GND.

**Land pattern.** The geometry is KiCad's footprint, and it matches the drawing exactly: pads 1.2 x 2.5 mm at ±3.25 mm, axial positions 1.60/4.60/8.60/9.70 mm from the front peg, and pegs 7.00 mm apart. One change, in `rev2:Jack_3.5mm_PJ-320D-4A_Horizontal`: the peg holes go from 1.6 to 1.2 mm. The drawing has 0.75 mm pegs and suggests 1.00 mm holes. 1.2 mm is EasyEDA's size, so a peg on the large side still seats. All three sources have the same handedness: looking into the jack, pads 2-4 are on the same side.

**Expected JLC CPL correction for J3: +90°.** EasyEDA has the mouth toward -y and its origin 0.80 mm further into the jack than KiCad's. Confirm in the placement preview.

**eFuse land pattern, U2 and U3 (`rev2:TI_RPW0010A_VQFN-HR-10_2x2mm`, step 4, 2026-11-29).** KiCad has no RPW0010A footprint; its RPU0010A is a different package. Drawn from TI drawing 4225183/A in `TPS25947.pdf`: p73 (land pattern, top view) and p74 (stencil). p72 is the bottom view and was not used for positions.
- Pads, in KiCad coordinates (y down): 5 (IN) and 6 (OUT) are 0.30 x 2.40 mm at x = -0.25 and +0.25. Pads 2/3 and 9/8 are 0.60 x 0.25 mm at x = ∓0.90, y = ∓0.225. Corner pads 1, 4, 7 and 10 are L-shaped: a 0.60 x 0.30 mm bar centred at y = ∓0.70, plus a 0.25 mm leg at |x| 0.60-0.85 running out to |y| = 1.20. Pin 1 is top left, pads 1-4 run down the left side and 7-10 up the right, as in figure 5-1.
- Every copper gap is 0.20 mm: 5 to 6, the centre pads to the side pads, and between neighbouring side pads. The solder mask opening is 0.025 mm per side (TI allows at most 0.05), which leaves a 0.15 mm web. JLC's minimum bridge is 0.10 mm (green, 1 oz; capabilities page read 2026-11-29; they now image the mask 1:1). Without that web, a solder bridge from 5 to 6 would bypass the eFuse and nothing would show it.
- Paste per p74: pads 5 and 6 each get two 0.28 x 1.06 mm apertures (82 %); the corner pads shrink by 0.0075 mm per side (93 %, measured on the deflated polygon; -0.0125 mm would give 89 %); pads 2/3/8/9 get full paste.
- Second source: EasyEDA's footprint for C3662789 has the same pad numbers and handedness, with pads 2/3/5/6/8/9 within 0.02 mm. Its corner bars sit 0.05 mm further out (y 0.60-0.90); TI's numbers were used.
- Test: a scratch board with U2, U3 and L1 ran autoroute (the L-pads included), kicad-cli DRC (0/0/0) and `verify_netlist.py` (22 pins = 22 pads; the numberless paste-only pads are ignored). Copper, paste and mask Gerbers were rendered and compared with p73 by eye.
- **Expected JLC CPL correction: 0°** (EasyEDA also has pin 1 top left).

**Buck inductor L1 (`rev2:L_Sunlord_SWPA4020S`).** From `rev2/datasheets/Sunlord_SWPA4020S_C83423.pdf` p2 (SWPA series, revised 2022-06-01): a = 1.9 mm gap, b = 1.1 mm pad width, c = 3.7 mm pad length, so the pads are 1.1 x 3.7 mm at x = ±1.5 and cover the 0.95 mm body-end terminals. EasyEDA's footprint is larger (1.6 x 3.5 mm at ±1.6). The 2022 PDF lists SWPA4020S2R2**NT** (±30 %, Isat 3.4 A, Irms 1.85 A); LCSC and EasyEDA list C83423 as SWPA4020S2R2**MT** (±20 %). Both have the same body and land pattern. The part is not polarised. **Expected CPL correction: 0°.**

**USB-C J1 (KiCad `USB_C_Receptacle_HRO_TYPE-C-31-M-12`, unchanged).** The HRO drawing (`USB-C_TYPE-C-31-M-12_C165948.pdf`) labels its recommended layout, left to right from the component side: A1/B12, A4/B9, B8, A5, B7, A6, A7, B6, A8, B5, B4/A9, B1/A12. KiCad's pads sit in the same order at the same x positions, and the drawing's pin table matches the netlist (A5 = CC1, B5 = CC2, A6/B6 = D+, A7/B7 = D-). KiCad's geometry matches the drawing's 1.64 mm (pad top to front slot), 4.18 mm (slot to slot), 5.78 mm (locating pegs) and 8.65 mm (slot rows). The one difference: the rear shell slots are drilled 1.2 mm long against the drawing's 1.4. EasyEDA's footprint also uses 1.2, and JLC assembles this part on it, so it was kept. EasyEDA puts the shell slots 0.15 mm closer to the signal pads than the drawing does. Expected CPL correction 0°, with the same orientation as EasyEDA; the origins differ by 1.57 mm along y, so check the centroid in the placement preview.

**TVS D1 (`rev2:D_SOD-123FL_MDD`).** MDD SMF5.0A datasheet (`MDD_SMF5.0A_C193402.pdf`, rev 2025A5): the p1 drawing and symbol put the colour band on the cathode, and p2 gives pads 1.2 x 1.2 mm with centres 3.2 mm apart (2.0 mm gap, 4.4 mm overall). KiCad's D_SOD-123F is smaller (1.1 mm pads at 2.8 mm), so a maker-pattern copy was drawn; EasyEDA matches MDD. Pad 1 = cathode = VBUS. Expected CPL correction 0°; check the band in the preview.

**Encoder SW3 (`rev2:RotaryEncoder_Alps_EC11E18244A5`).** The Alps product page for EC11E18244A5 has the mounting-hole figure, viewed from the mounting side. It shows Ø1.0 (+0.1) terminal holes at 2.5 mm pitch, an A-C-B row and a D-E switch row 14.5 mm apart, and mounting slots 1.5 x 2.6 mm at 12.5 mm outer to outer: centres 11.0 mm apart, 7.5 mm from the A-C-B row. KiCad's footprint has the slot centres 11.2 mm apart, so the rev2 copy moves them to 11.0 and drills 1.6 x 2.7 mm slots and 1.05 mm terminal holes (the top of Alps's tolerance band). The push switch is real: D/E = S1/S2, with no polarity. C (common) is the middle pin in all three sources. A/B handedness matches Alps (with D-E above A-C-B, A is on the left); a swap would only reverse the turn direction in firmware. EasyEDA's footprint uses 2.54 mm pitch, which is wrong.

**Buttons SW1/SW2 (KiCad `SW_Push_1P1T_XKB_TS-1187A`, unchanged).** The XKB drawing (`XKB_TS-1187A_C318884.pdf`) shows the A-B pair (top row, top view) joined, the C-D pair (bottom row) joined, and the switch between the rows. KiCad names the top row 1 and the bottom row 2, so the netlist's 1 and 2 are the two sides of the switch. If the pairing were wrong, the button would read as permanently pressed: ESP_EN held low. Pads match the drawing: 1.0 x 0.75 mm at x = ±3.0 and y = ±1.875 (7.0/5.0 and 4.5/3.0 mm outer/inner). EasyEDA's symbol puts pins 1 and 3 on one side, which looks like the opposite pairing; it is a drawing layout, not connectivity.

### Main board layout (step 5, 2026-11-29)

Positions in mm from the board's top-left corner, x right, y down, top view. The board is 70 x 50 mm, 1.6 mm thick, with corner radius 1 mm. All values come from `tools/build_main.py` and are checked on the finished board by `tools/check_layout_main.py`.

| Item | Position | Note |
|---|---|---|
| J3 3.5 mm jack | x 8.0, mouth through the bottom edge | body front on the edge, 2.0 mm barrel proud |
| J2 RJ45 | x 42.0 (pin-field centre), opening through the bottom edge | face 0.45 mm proud (Ckmtw drawing) |
| J1 USB-C | x 63.5, mouth through the bottom edge | about 1.0 mm proud (HRO drawing: edge = front shell slot + 5.79) |
| Knob shaft (SW3) | x 60.0, y 14.6 | EC11E vertical; shaft tip 24.5 mm above the board (Alps drawing, step 8) |
| Status LED D2 | x 49.5, y 12.0 | by the knob (spec 4.8) |
| RESET / BOOT buttons SW1, SW2 | x 19.5 and 28.0, y 46.0 | top-actuated, 4 mm in from the connector edge: pinholes in the lid, or lid off |
| ESP32 module, antenna end | top edge, x 19-37 | keep-out band x 4-52, y 0-6: no metal in the enclosure there |
| M2 holes | (2.7, 8.4), (67.2, 2.8), (16.0, 39.5), (54.5, 47.3) | H1 is below the antenna keep-out on purpose |

- **Layers:** F.Cu signals; In1 GND, In2 +3V3, both unbroken apart from the antenna keep-out; B.Cu signals. The audio strip runs down the left edge (U8 LDO, U9 DAC, attenuator, U10 amp, J3). The LED loop (J1, U2, U3, J2) sits in the bottom-right corner, and every audio part lies left of it. This is how spec 4.5's "LED return joins ground only at USB-C" is met without cutting the plane: the LED current returns through the plane under its own short loop, far from the audio parts.
- **High-current copper is drawn by script**, not left to the autorouter: VBUS 0.5 mm with an 0.8 mm B.Cu join, +5V U2 to U3 0.8 mm, +5V_LED 0.5 mm, buck switch node 0.5 mm. The TVS sits beside the USB-C VBUS pads.
- **USB-C edge:** the HRO drawing's 5.79 mm to the PCB edge is measured from the front shell-slot line, as read here. The drawing is not to scale and the dimension could also be read from a line about 0.5 mm away. Either reading leaves the mouth proud and the rear shell legs well inside the board. Check the mouth against the enclosure wall on the first article.
- **Knob and lid (closed in step 8):** the RJ45 is 12.6 mm tall (Ckmtw drawing) and sets the lid underside at 13.8 mm above the board. The Alps drawing for EC11E18244A5 puts the shaft tip **24.5 mm** above the board: body 4.5, then L1 = 20 from the body top (a Ø7 boss 7 long, then a Ø6 D-shaft with a 4.5 mm flat on the top 10 mm). The step-5 note's 20 mm was L1, not the height; Alps's STEP model agrees (seating plane to tip 24.5). Push travel is 1.5 ± 0.5 mm. With a 2 mm lid, 8.7 mm of flatted shaft stands above the lid. The printed knob sits 2.5 mm above the lid, which covers the 2.0 mm maximum travel plus 0.5 mm, and grips 6.2 mm of the flat. No encoder change needed.
- **Known compromise:** USB D+/D- are long (70-80 mm; the exact figure changes with each routing run), because the module's USB pins face left and USB-C is in the right corner. At full speed (12 Mb/s) this has no electrical cost.

## 6. First-article tests

There is no breadboard (user decision, 2026-11-29). The first JLC order (2 main, 4 eye and 2 jack boards assembled) is the test article, and the design carries margin and option footprints so that fixes are BOM or firmware changes. What the first article must prove, with pass criteria:

| Test | Pass |
|---|---|
| Supply rails on the test pads (section 5), LEDs off, before headphones are connected | TP4 +5V 4.7-5.3 V, TP6 +3V3 and TP7 +3V3A 3.2-3.4 V, TP5 +5V_LED near 0 V until the switch is enabled |
| Jack J3 pinout, unpowered, before the amp is ever enabled: continuity with a TRS plug inserted | Plug tip to HP_L (U10 pin 12), ring to HP_R (U10 pin 3), sleeve to GND; tip and ring not shorted to GND |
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

The steps are in `rev2/PLAN.md`: boards drawn by script in KiCad from each board's `netlist.csv`, checked pin by pin against datasheets and against the finished layout, then uploaded to JLCPCB. Enclosure and eye cups follow, designed around the real boards and reusing the v11 lessons (pegs plus clips, generous FDM clearances).

## 8. Open questions for the user

- **Phone or knob first:** the default is both; the web page is the full control, the knob covers start, pause, volume and brightness.

Settled: generic X400-style goggles for the first article; 1.5 m cable. Decided 2026-11-29:
- LED-rail limit: cut-off (section 4.4).
- Headphones: Sennheiser HD 6XX, V_max 0.32 V (section 4.5, 2026-12-23).
- Jack board: its own JLC order with its own BOM and CPL, not panelised with the eye boards. Check on the order page whether JLC Economic PCBA takes 4-layer boards, and its rule for the RJ45 overhanging the edge.
