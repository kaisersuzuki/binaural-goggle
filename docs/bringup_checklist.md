# Bring-up checklist: PCB rev 1.1 + firmware v3.0

> **Rev 1.1, retired.** The current design is rev 2: see the [main README](../README.md).

Work top to bottom. Each stage ends with a check; do not go on until it passes.
The reasons for every step are in [`hardware_review_rev1.1.md`](hardware_review_rev1.1.md). Header positions and pin order are in its "Plug-in map".

This order needs **no soldering on the board** up to the lights. The lights need one fix that is either soldering or conductive epoxy (stage 6).

Tools: multimeter, flush cutters or a sharp hobby knife, PICkit 4, 3.3 V USB-UART adapter, female-female Dupont jumper wires.
Parts: 1x 10 kΩ (leaded), 1x 1 µF ceramic (leaded), 1x 100 nF ceramic (leaded), a short piece of solid wire, 5 mm LED, 2x 220 µF 6.3 V electrolytic (amplifier option A).

Ground for every measurement: **H5 pin 5**. H3 pin 1 and H1 socket 5 get plug-ins later.

---

## Stage 0: power off, dsPIC out of its socket

- [ ] **Wire link in the empty dsPIC socket, positions 37 and 39.** These are the 4th and 2nd positions from the left on the row nearer the transistors (pin 1 is bottom-left, pin 40 top-left). This holds the headphone amp's enable pin low while no chip drives it. **Remove it before inserting the dsPIC** (stage 4).
- [ ] Measure across **R1** (next to H5, lower end). Expect **about 1.2 MΩ**: the BOM part is a 1.2 MΩ resistor. The lights need the stage 6 fix. If it reads 100 Ω, skip that fix.

## Stage 1: first power, nothing plugged into any header

- [ ] Supply is **regulated 7.5 V**. Confirm polarity at CN1 with the meter: pin 1 (lower) ground, pin 2 (upper) positive. There is no reverse-polarity protection.
- [ ] Power on. Measure:
  - [ ] 3V3 (H3 pin 2): 3.2 to 3.4 V, steady
  - [ ] 5V (H5 pin 4): 4.9 to 5.1 V, steady
  - [ ] IO0 (H3 pin 4): **near 0 V. This is expected for now**: U5 is holding it low, which keeps the ESP32 in download mode for stage 2
  - [ ] EN (H3 pin 3): above 3 V
- [ ] Touch U4 and U6 after a minute. Warm is fine. Hot with nothing connected, or a voltage that wanders: suspect regulator oscillation (review, "Watch items"). U8 (small square chip by H4) should be cold.
- [ ] Power off.

## Stage 2: flash the ESP32-S3 (before cutting U5)

Wire the USB-UART adapter (3.3 V logic) to H3:

| H3 pin | Label | Adapter |
|---|---|---|
| 1 | GND | GND |
| 2 | 3V3 | leave unconnected |
| 5 | TX0 | adapter **RX** |
| 6 | RX0 | adapter **TX** |

- [ ] Power the board on. No jumper is needed: IO0 is already low.
- [ ] In `firmware/esp32/`: `pio run -e goggle -t upload`. Expect "Chip is ESP32-S3" and "Hash of data verified".
- [ ] Power off. Remove the adapter.

## Stage 3: cut U5 pin 4, power off

U5 is the SOIC-8 on the left edge, between U6 (above) and U4 (below). Its pins 1-4 are the lower row, numbered left to right. **Pin 4 is the lower-right pin**, the one nearest the dsPIC socket.

- [ ] Meter on continuity: H3 pin 4 to U5 pin 4 should **beep**. This confirms you have the right pin.
- [ ] Cut the pin between the package and the pad, then bend the stub up slightly so it cannot touch the pad.
- [ ] Check: H3 pin 4 to the U5 pin 4 pad no longer beeps.
- [ ] Fit the **1 µF from H3 pin 1 (GND) to pin 3 (EN)**: a female-female jumper on each pin, capacitor legs pushed into their free ends.
- [ ] Power on. IO0 (H3 pin 4) now reads **above 3 V**.
- [ ] Check: WiFi network **BinauralGoggle** appears. Join it (password in `main.cpp`) and open `http://192.168.4.1`. The top line says "dsPIC NOT RESPONDING", which is correct at this stage.

## Stage 4: program the dsPIC

- [ ] Build in MPLAB X: new standalone project, device **dsPIC30F4013**, tool PICkit 4, compiler XC16.
      Add `firmware/dspic/src/dspic_firmware.c` (leave `dds_tables.h` beside it).
      Project properties, xc16-gcc, optimisation level **1**. Build. Expect no errors.
- [ ] Power off. **Remove the wire link from socket positions 37/39.** Insert the dsPIC (notch toward the pin 1 marking).
- [ ] Wire the PICkit 4 to H1 with jumper wires:

| PICkit 4 pin | Signal | H1 socket |
|---|---|---|
| 1 | MCLR | 1 |
| 2 | VDD (sense) | 3 |
| 3 | GND | 5 |
| 4 | PGD | 2 |
| 5 | PGC | 4 |

- [ ] In the project properties for the PICkit 4, set power to "target powered by the board". Do **not** power the target from the PICkit.
- [ ] Power the board on. "Make and Program Device". Expect "Programming/Verify complete". A blank or half-programmed chip does not drive the amp's enable pin, so touch U8 afterwards: it should not be hot.
      If erase or verify fails, see "Programming the dsPIC at 3.3 V" in the review.
- [ ] Power off. Disconnect the PICkit. Fit the H1 plug-ins:
  - **10 kΩ MCLR pull-up**: one leg into H1 socket 1 (MCLR, outer column, nearest the board edge); the other leg into the end of a female-female jumper whose other end goes on H3 pin 2 (3V3).
  - **100 nF** into H1 sockets 3 and 5 (decoupling near the dsPIC).
  - Pull both whenever the PICkit is connected again.
- [ ] Power on.

## Stage 5: link check

- [ ] Reload `http://192.168.4.1`. Top line: **"dsPIC online, firmware 3.0"**.
- [ ] Press Status. Expect a line starting `BEAT:4.0 CAR:200.0 VOL:30` that contains `AMP:OFF`. The amplifier stays off at boot on purpose.

If it still says not responding, press Log and look at what was sent and received.
With the meter: dsPIC pin 1 (MCLR) should be at 3.3 V, and pins 11, 21, 32, 40 at 3.3 V.

## Stage 6: lights

- [ ] **If R1 read 1.2 MΩ, fix the six LED resistors first** (R1, R2, R3, R16, R17, R18, the column beside H5). Choose one:
  - Solder a 100 Ω 0603 on top of each one.
  - Or, solder-free: bridge each resistor end to end with conductive silver epoxy, then put a **100 Ω resistor in series with each of the six LED wires** in the goggle harness. Without those harness resistors the LED current is unlimited. Check under magnification that no epoxy joins neighbouring pads.
- [ ] Before plugging in the goggles, use a single LED with its own resistor. Anode to H5 pin 4 (+5 V), cathode to H5 pin 1. In the web page set mode **Solid** and colour A red: the LED lights. Set colour A to black: it goes out.
- [ ] Repeat for green (pin 2), blue (pin 3), and eye B (pins 6, 7, 8).
      If a channel never switches: 74HC14 threshold problem (review item 16). U2 and U15 are soldered, so the fix needs an iron.
- [ ] Confirm the goggle LEDs are **common anode** and wired to the H5 pin map. Plug in.
- [ ] Mode Alternate, 4 Hz: the eyes flash in turn, four flashes per eye per second.

## Stage 7: sound (option A, experimental)

- [ ] Fit a 220 µF capacitor in series with OUTL and with OUTR between H4 and the jack, positive end toward the board.
- [ ] Use cheap earbuds. Volume at 10 %.
- [ ] Press **Amp: ON** in the web page. Keep a finger near U8 (the small square chip by H4) and stay with it.
- [ ] Stop at once (**Amp: OFF** or power off) if U8 gets too hot to touch, the 5 V reading at H5 pin 4 drops, the regulators heat up sharply, or the sound is a harsh buzz. Then go to option B or C in the review; both need soldering.
- [ ] If it holds for two minutes: listen for a steady low tone that seems to pulse slowly. Raise the volume gradually.
- [ ] Measure DC on the jack side of each capacitor to ground: it should be about 0 V.
- [ ] If option A works long term, set `AMP_AT_BOOT` to 1 in the dsPIC firmware so the amplifier starts by itself.

## Stage 8: over-the-air update check

- [ ] `http://192.168.4.1/update`, user `admin`, password as `OTA_PASS` in `main.cpp`. Upload `.pio/build/goggle/firmware.bin`.
      Or: `pio run -e goggle_ota -t upload` while joined to the goggle's WiFi.
      From here on, the ESP32 is updated over WiFi. H3 and the U5 cut stay as they are.
