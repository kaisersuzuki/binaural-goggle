# Main board layout checklist

DRC passes noisy boards, so the layout is also checked against this list. Items marked **[script]** are measured on the finished `.kicad_pcb` by `tools/check_layout.py`; the rest are checked by eye on the render and recorded in PLAN.md.

## Mechanics
1. **[script]** Board outline is a closed rectangle of the size in `build_main.py`. Four M2 holes are at least 1.5 mm (copper 0.3 mm) from every edge.
2. **[script]** Connector faces on the bottom edge, each from its footprint and the maker's drawing:
   - J1 USB-C: board edge at front shell slot + 5.79 mm (HRO drawing), so the mouth is about 1.0 mm proud.
   - J2 RJ45: board edge 4.80 mm in front of the pegs (Ckmtw drawing), with the face 0.45 mm proud.
   - J3 jack: board edge at the body front, so the 2.0 mm barrel is proud.
   - J4 expansion socket (right edge): body front 0.3-1.2 mm inside the edge, contacts behind it, pins in Qwiic order.
3. **[script]** No courtyard crosses the board edge except the three connector mouths.
4. Encoder shaft centre, knob position and part heights are recorded for the enclosure (step 8). The RJ45 body is the tallest part next to the encoder body.

## RF
5. **[script]** Antenna keep-out from the module footprint (all copper layers): no tracks, vias, zone fill or pads of other parts inside it, and the module's antenna end sits on the top board edge.

## Power
6. **[script]** Main current paths are scripted and locked: VBUS USB-C to U2 (0.5 mm, pads joined at 0.8 mm on B.Cu), +5V U2 to U3 (0.8 mm, B.Cu), +5V_LED U3 to RJ45 4/5 (0.5 mm), BUCK_SW (0.5 mm, no routed copper). Routed branches (TVS, ESD, divider taps, decoupling, +3V3A at about 30 mA) may neck down to JLC's 0.15 mm.
7. **[script]** Every IC supply pin has its decoupling capacitor within 3 mm, pad edge to pad edge (map in `tools/check_layout_main.py`). Exceptions, each with its reason in the map: C35 within 5 mm (TPA6138A2 datasheet p14), C4 within 5 mm (the eFuse stub area keeps parts 2.5 mm off), C10 within 3.5 mm (buck output, beside L1's large pad).
   ESD parts sit within 5 mm of their connector: D3/D4 at J3, U11 at J4.
8. **[script]** Buck loop: U4 VIN capacitor C9, U4 and L1 within a 10 mm circle; C10 next to L1 pin 2.
9. The eFuse IN/OUT bars are fed from both ends.

## Partitions (spec 4.5: LED return currents away from audio)
10. **[script]** The LED loop (J1, U2, U3, J2 and their power copper) lies entirely right of the audio area. No part of the audio area (U8, U9, U10, J3 and their passives) lies between J1 and J2, or inside the bounding box of J1-U2-U3-J2.
11. L2 is one unbroken GND plane except the antenna keep-out. Ground meets the LED return only through that plane; with the LED loop in the right-hand corner and audio on the left, no LED return current crosses the audio area. This is how the spec's "join only at USB-C" sentence is met without cutting the plane.

## Signals
12. **[script]** USB_DP/USB_DN: through U1, both on the same layers, length difference under 10 mm and each under 150 mm. Full speed only (12 Mb/s, 4-20 ns edges), so no impedance target. The pair is long (about 80 mm) because the module's USB pins (left side) face away from the USB-C (right corner), which the audio/LED partition fixes in place; USB full speed runs over metres of cable, so this costs nothing electrically.
13. **[script]** LED_CLK, LED_DAT, I2S_BCK, I2S_LRCK and I2S_DOUT: no segment on In2 (L3, the +3V3 plane); every segment on F.Cu or B.Cu.
14. **[script]** HP_L/HP_R and the attenuator nodes stay inside the audio area.

## Gates (from make_board.sh)
15. DRC 0 errors, 0 warnings, 0 unconnected; IPC-D-356 netlist check clean; schematic check clean.
