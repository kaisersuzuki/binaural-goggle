# Rev 2 firmware

One ESP32-S3 runs the phone page, sound, light, knob and LED power protection. It compiles and the
logic is tested on a computer. **It has never run on hardware**, because no rev 2 board exists yet.

```bash
test/run.sh                    # pin map against the netlist, then the logic tests (no hardware)
pio run                        # build
pio run -t upload              # first flash, over USB-C
pio device monitor             # shows the WiFi name and password; type i to show them again
```

Later updates go through the page: Box settings, New firmware, `.pio/build/goggle/firmware.bin`.
New firmware is confirmed once it has run for 10 seconds and no session is playing. Until then, a
restart or power cut brings the old one back.

On the box's own WiFi, the WiFi password protects everything. On a home WiFi, **anyone on that
network can use the page**: start sessions, change volume, brightness and settings. Only firmware
updates ask for the box password.

## Files

| File | Job |
|---|---|
| `lib/core/` | Every decision about light and sound. Plain C++, no hardware calls. |
| `src/main.cpp` | Audio output, LED data, power switch, watchdog, knob, voltage readings. |
| `src/web.cpp`, `src/page.h` | WiFi, page, saved sessions, settings, updates, USB log. |
| `src/pins.h` | Generated from `rev2/main/netlist.csv` by `tools/gen_pins.py`. Do not edit. |
| `src/latency.h` | Delay that lines light up with sound. Calculated; correct it after measuring. |

## Rules to keep

- `LedOutput::encode` is the only way to make an LED frame. The power limits are inside it: 0.5 W
  average per eye by default, 1 W at most, 0.6 A peak for both eyes (0.25 A if the charger does not
  advertise 1.5 A or more and "Strong charger" is off).
- `LedGate` is the only thing that turns on LED power. It needs the goggles' plug voltage for
  100 ms, a supply between 4.0 and 5.30 V, a good LED rail and fresh sensor readings.
- Only the stimulation task feeds the hardware watchdog (500 ms).
- No flash writes while a session runs. Saving is refused until it is paused or stopped.
- If the web side makes no progress for 30 seconds and no session is playing or paused,
  the box restarts itself.
- The LED frame ends in zeros, never ones: a slipped chain would show ones as full white.
- GPIO0 is the BOOT button and GPIO13 is LED power. Keep `mck_io_num` and the SPI setup as they are,
  because the library defaults would take over those pins.

## Knob

Turn: volume. Press: start or pause. Hold and turn: brightness. Hold: next session.

## Check on the first board

The full list is in `../design_spec.md` section 6. For the firmware:

1. USB key `s` prints voltages, plug reading and switch states. Compare them with a multimeter, then
   use Box settings, Calibrate (pad TP4).
2. USB key `H` hangs the stimulation task on purpose. The light must go out and the box must restart.
3. Turning the knob clockwise must raise the volume. If not, swap A and B in `Encoder::step`.
4. Measure light against sound and correct `LIGHT_DELAY_MS`.
5. Check that LED data still reads correctly with the zero-ended frame at the far eye.
6. Force a crash (`abort()`) during a session in a test build. Light and sound must stop at once, not
   only after the restart.
7. Drop the phone's WiFi halfway through an update. The box must restart by itself with the old
   firmware.

## Not done

- Session editor with free curves (sessions have start, middle and end rhythm only).
- Colour changes during a session, drone sounds, home automation, pulse sensor on the expansion socket.
- The spec's 10-minute full-white heat test: the power limits block it on purpose. It needs a
  separate test build.
