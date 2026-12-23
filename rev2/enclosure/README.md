# Rev 2 enclosures (step 8)

OpenSCAD models around the three rev 2 boards. All board geometry comes from `boards.scad`, which `tools/export_mech.py` generates from the `.kicad_pcb` files. Do not type board coordinates by hand.

```bash
rev2/tools/make_enclosure.sh     # export -> clearance gates (with planted faults) -> STLs + renders
```

| File | Parts |
|---|---|
| `box.scad` | control box: `tray`, `cover`, `knob`, `fit_coupon` |
| `pod.scad` | eye pod: `cup` (`-D d_diff=10/12.5/15`), `cap`, `diffuser`; goggle `plate`; `fit_coupon` |
| `jack_holder.scad` | jack-board holder on the strap: `tray`, `cover` |
| `common.scad` | pocket tray, cover with rabbet and detents, pegs, lid tubes, board model |

## Gates

`tools/scad_check.py` renders each model's `check` part. A gate passes only if OpenSCAD reports an empty result with no warnings. Surface contact is allowed and listed: the board on its standoffs, the flange on the plate. Each `check` part holds three kinds of test:
- **Seated:** the printed parts against the board model, and against each other (tray against cover, cup against cap). The board model covers the board, every part (F.Fab outline x datasheet height), through-hole leads, mated plugs, and the knob pushed down by its maximum travel.
- **Assembly sweeps:**
  - each cover lowered in 0.5 mm steps onto the fitted board (the jack holder's JST cable already plugged in)
  - the pod cap slid onto the loaded cup, cables in place
  - each pod pushed into the plate, turned back by the twist angle, for both eyes, using the same placement module as the assembly view
- **Planted faults** in `make_enclosure.sh`, each of which must fail:
  - a block inside a part on each board
  - the box cover without its drop-through cuts
  - the box without its expansion-socket opening
  - pod lugs moved into the plate
  - a pod pushed in turned 180 degrees
  - a cap without cable notches
  - a 6 mm cap on the 10 mm cup

Handedness: `export_mech.py` checks the exported frame against facts taken from the spec, not from the board file. USB-C must be right of the RJ45, and the RJ45 right of the jack. The knob must be top right at (60.0, 14.6). Eye J1 must be on the top edge. A mirrored export fails these checks.

What the gates do not cover:
- Plug overmold sizes. The openings are 12.4 x 6.6 mm for USB-C, 10.5 mm diameter for the 3.5 mm plug, and the RJ45 face outline + 0.3 mm. Try your own cables on the fit coupon.
- The expansion plug: the envelope (6.4 x 3.3 mm) is an estimate for a JST-SH plug with wires; the opening in the right wall is 9.0 x 4.6 mm.
- The 3.5 mm barrel height, which the drawing leaves open. The slot covers barrel centres 2.5-3.6 mm above the board.
- Anything about the goggles. See "Still to measure" below.

## Print (QIDI Q2, PETG, 0.2 mm, 4 walls, no supports)

STLs are in `stl/`, already in print orientation.

| STL | Colour | Qty | Notes |
|---|---|---|---|
| `box_fit_coupon` | any | 1 | Print first. Tray corner with the USB-C notch, a peg on the H4 standoff, and three knob bores. Notches on each bore's rim mark its size: 1 = -0.1, 2 = nominal, 3 = +0.1 mm |
| `box_tray`, `box_cover`, `box_knob` | opaque | 1 each | Set `knob_bore` from the coupon |
| `pod_fit_coupon` | opaque + white | 1 | Board counterbore with one JST notch, diffuser ring and disc, plate hole with pad |
| `pod_cup_d12.5` | opaque | 2 | Start with 12.5. Print d10 and d15 for the evenness test (spec 6) |
| `pod_cap` | opaque | 2 | 3.5 mm skirt, so it clears the flange cone even on the d10 cup |
| `pod_diffuser` | **white** | 2 | 1.0 mm. Press-fit into the cup's rear end |
| `jack_tray`, `jack_cover` | opaque | 1 each | |
| `lens_plate_PLACEHOLDER` | — | — | **Do not print.** Placeholder outline until the lens is traced |

White PETG lets light through, so only the diffusers are white. Cups, caps and the plate must be in the opaque colour, or light leaks between the eyes.

## Assembly

**Box:**
1. Set the board on the four pegs in the tray.
2. Press the cover down until the detents click.
3. Push the knob onto the D-shaft.
4. RESET and BOOT are under the two pinholes by the connectors (use a paperclip). The status LED shows through the hole near the knob.

**Pods:** both pods go in the same way round, J1 (IN) toward the wearer's left.
1. Press the white diffuser into the cup's rear end, flush.
2. Plug the JST cables into the eye board.
3. Drop the board, LEDs first, into the cup's front counterbore, with the cables in the two notches.
4. Slide the cap over the front end until it clicks. The cap notches go over the cables.
5. Push the pod into the plate and turn it about 30 degrees, until the cable notches are horizontal. The lugs differ in width, so the pod enters only the right way round.

The chain runs: jack board → left pod J1 → left pod J2 → right pod J1 (a 50 mm JST-SH cable across the nose). Right pod J2 stays empty.

**Jack holder:**
1. Thread the strap down through one slot in the floor, under the tray, and up through the other.
2. Fit the board and cover the same way as the box.
3. Point the RJ45 back along the strap toward the box.
4. Zip-tie the Cat6 cable to the strap 30-40 mm behind the holder.

## Still to measure (blocks the lens plate only)

Pop the lens out and:
1. **Trace its outline.** A flatbed scan, or a photo square-on over 5 mm grid paper, is fine. The trace becomes `lens_outline.svg`, set in `pod.scad` with `lens_svg`.
2. **Lens thickness at the edge**, where it sits in the frame groove: `plate_t`.
3. **Pupil distance**: `ipd`. Also where the pupils sit relative to the lens centre: `eye_y`.
4. **Strap width and thickness**: `strap_w` and `strap_t` in `jack_holder.scad`.

The plate prints flat and bends into the frame like the original lens. The 1.2 mm pad around each pod hole keeps the pod seat flat. Whether the plate holds the wrap curve without a pre-curved print is a first-article question.
