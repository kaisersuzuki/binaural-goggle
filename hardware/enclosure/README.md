# Enclosure

> **Rev 1.1, retired.** The current design is rev 2: see the [main README](../../README.md).

**v11 is the last version for PCB rev 1.1**, a ground-up redesign. It does not fit the rev 2 board, whose enclosures are in [`rev2/enclosure/`](../../rev2/enclosure/). Earlier versions (v7 to v10.3) are kept for history only. They used guessed hole positions (±38, ±27) and guessed connector sizes. Do not print them.

Source: `scad/enclosure_v11.scad` (OpenSCAD, parametric). STLs: `stl/v11_*.stl`.

## What it is

- Outside size 93.8 x 111.5 x 40.4 mm (body plus lid).
- Board geometry comes from the netlist: outline 82.0 x 60.0 mm, 3.2 mm holes. The bottom pair of holes sits 0.51 mm to the right of the top pair.
- **No inserts, no screws.** The board drops onto four pegs through its mounting holes (each peg sticks 4 mm above the board and runs up inside a lid tube) and clicks under two snap clips on its short edges. To release it, push a clip outward with a fingernail. Four tubes on the lid press on the hole pads, so the board stays put even if a clip breaks.
- Lid: locating lip with two snap detents. Pry it off at the panel end.
- 24 mm clearance above the board, enough for Dupont plugs on H3, H4 and H5 and their wires. 10 mm below the board for through-hole leads.
- Vents over and beside U4/U6, the two regulators.
- A 40 mm cable bay between the board and the connector wall.
- **Connector panel plate**: a separate flat part that slides into rails in the +Y wall. Changing a connector means reprinting only the plate (about 15 min). The default plate has three standard keystone openings (left to right from the outside: RJ45 goggle cable, 3.5 mm audio, DC barrel) and a 5 mm LED hole.

## Parts

| File | What | Print orientation |
|---|---|---|
| `v11_fit_coupon.stl` | Floor, standoffs, pegs and clips only. **Print first** (short print) and pop the real board on. | flat |
| `v11_ks_coupon.stl` | Three keystone openings: -0.4 / nominal / +0.4 mm (the notch marks -0.4). Snap a keystone into each. | flat |
| `v11_body.stl` | Body | opening up |
| `v11_lid.stl` | Lid | top face down (as exported) |
| `v11_plate.stl` | Connector panel plate | flat |

## Printing (QIDI Q2, PETG)

0.2 mm layers, 4 walls, 25 % gyroid infill, no supports, brim off. PETG or ASA rather than PLA, because the regulators warm the box. Snap keystones into the plate before sliding it into the body.

## Adjusting

All sizes are named parameters at the top of the SCAD file. The ones most likely to need a tweak after the coupons:

| Parameter | Default | If... |
|---|---|---|
| `peg_d` | 2.9 | the board will not drop onto the pegs: lower it by 0.1 |
| `clip_gap` | 0.25 | the board is loose sideways: lower it. Too hard to snap in: raise it |
| `hook_in` | 0.8 | the clips do not hold firmly: raise it to 1.0 |
| `ks_w`, `ks_h` | 14.9, 16.3 | use whichever ks_coupon opening fitted |
| `ks_x`, `led_pos` | | moving connectors on the plate |

Export a part:
```bash
cd hardware/enclosure/scad
openscad --export-format binstl -o ../stl/v11_body.stl -D 'part="body"' enclosure_v11.scad
```

Clearance check: the result must be empty. It tests the enclosure against component keep-outs (with mated Dupont plugs) and rough keystone bodies.
```bash
openscad -o /tmp/check.stl -D 'part="check"' enclosure_v11.scad   # expect "Current top level object is empty"
```

## Harness (no solder on the board)

| From | To | How |
|---|---|---|
| H5 (8 pins) | RJ45 keystone | 8 female Dupont jumpers, cut, punched into a toolless keystone, H5 pin n to keystone position n (any straight-through patch cable then carries pin n to the goggles) |
| H4 (GND, R, L) | 3.5 mm keystone | Dupont jumpers to a screw-terminal 3.5 mm keystone. Amplifier option A: 220 µF in series with L and R, + toward the board |
| CN1 (JST-XH 2P) | DC keystone | pre-crimped XH pigtail to a screw-terminal 5.5 x 2.1 keystone. **CN1 pin 1 is ground** |
| H2 (status LED) | 5 mm LED in the plate | female Dupont jumpers on the LED legs, long leg (anode) to H2 pin 1 |
