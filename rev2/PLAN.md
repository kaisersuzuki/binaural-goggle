# Rev 2 build plan

Goal: manufacturing files (Gerbers, drill, BOM, CPL) for the main board and the eye boards that can be uploaded to JLCPCB with no human edits. Claude draws everything in KiCad from scripts. The user's only steps: upload, check JLC's placement preview, pay.

**What can be promised:** pin-by-pin datasheet review, DRC against JLC's rules, and an independent check of the finished board against the netlist. Not "perfect": the first order of 5 is the test article, and CPL rotations are only confirmed in JLC's preview.

## Decisions so far (2026-11-29)
- Spec: `design_spec.md`.
- Toolchain: KiCad 10 (Homebrew cask), scripted through its Python API and `kicad-cli`. Freerouting for non-critical nets only.
- Main board: 4 layers with a solid ground plane.
- Goggles: the user has generic X400-style ski/moto goggles (single wrap lens, foam face pad, elastic strap). Use them for the first article. The eye boards do not depend on the goggle choice. The pods (cup + diffuser + eye board) are designed later and can move to a contoured sleep mask if comfort calls for it.
- Cable: 1.5 m slim Cat6, RJ45 at the box (plug ID scheme in the spec).
- Commits are on branch `rev2-design`.

## Steps
1. ~~**Toolchain pilot on the eye board.**~~ Done 2026-11-29. `rev2/tools/make_board.sh eye` runs netlist → placement → scripted power → Freerouting → DRC; `jlc_outputs.py` writes Gerbers, drill, BOM and CPL; `verify_netlist.py` diffs the board against `netlist.csv`. What the pilot proved and decided:
   - **Freerouting 2.5.0** (`~/.local/share/freerouting/`) runs headless in seconds. It routes signals only. Power is drawn and locked by script (pad → track → via → plane), because Freerouting mishandles plane nets. `autoroute.py` patches the DSN: inner layers become power layers, and plane nets are removed.
   - **DRC gate:** kicad-cli reads its rules from the `.kicad_pro`, so `pcbtools.write_project_rules()` writes the JLC rules there on every save. A planted short makes kicad-cli exit non-zero. Tracks at 0.15 mm and gaps at 0.152 mm fail under the defaults and pass once the rules are written, which shows they are loaded.
   - **Netlist check:** pad nets come from kicad-cli's IPC-D-356 export, a separate code path from the build script. A planted wrong net is caught. Together with zero unconnected items in DRC, a clean result means the copper matches `netlist.csv`.
   - **Pipeline failure lesson:** a crashed build step inside a shell pipe went unnoticed and DRC ran on a stale board. All scripts now run with `set -euo pipefail`.
   - **Schematic PDF:** to be generated from `netlist.csv` as a KiCad schematic with a net label on every pin (no wires). kicad-cli then exports the PDF and also its own netlist, which gives a third cross-check. Not built yet; do it with step 3.
   - **CPL rotation:** JLC's zero orientation for the SK9822 (C2829089) and the JST SM04B are unknown. Check pin 1 against the chamfer, and the connector openings, in JLC's placement preview, and correct the rotation in `jlc_outputs.py` if needed. On the jack board, J1 (RJ45) should need no correction because its footprint matches the EasyEDA one; check U1 (SOT-23-6) pin 1 and J2 the same way.
   - **Eye board result:** 34 mm round, 4 layers (L2 GND, L3 +5V), single-sided assembly, JST IN and OUT only. All 7 LEDs share one orientation; the chain runs row by row. DRC: 0 errors, 0 warnings, 0 unconnected. JST jumper cables must be pin 1 to pin 1.
   - **Gerber check:** the zip parsed with gerbonara has all 11 layers, the outline and 38 drills at 0.3 mm. The inner planes are filled, with clearance rings only around foreign-net vias.
   - **One entry point:** `rev2/tools/make_board.sh <board>` runs build → autoroute → DRC → netlist check → JLC files and stops on any failure. Both gates (kicad-cli and `drc_summary.py`) exit non-zero on a planted short.
   - **Goggle-end RJ45 (user decision, 2026-11-29):** no soldering anywhere. A stock patch cable runs from the box to a small **jack board** at the temple (spec 4.3a), which feeds the left eye over JST-SH. The cable pads and ID resistor moved off the eye board.
2. **Close open spec items.** Done 2026-11-29.
   - ~~**Jack board**~~ Built (spec 4.3a): `rev2/jack/`, 28 x 22.2 mm, 4 layers, RJ45 + plug-ID resistor + USBLC6 ESD + 10 µF + JST OUT + 2x M2. DRC 0/0/0, netlist check clean, JLC files in `manufacturing/jack/`.
     - The RJ45 drawing (C385834) has no pin numbers. Pin 1 comes from three sources that agree (EasyEDA footprint, KiCad's Connfly tab-up footprint, the T568 rule); evidence is in the footprint `descr` and the spec. DRC and the netlist check cannot catch a footprint numbering error, so this was checked by hand.
     - Decision: the main board uses the same jack and footprint, so a numbering error would cancel through a straight-through cable.
     - `make_eye.sh` became `make_board.sh <board>`; both boards run through the same gates. Planted faults re-tested on the jack board: a wrong net in the CSV fails `verify_netlist.py`; a planted short fails both DRC gates. kicad-cli now runs with `--exit-code-violations`, which also fails on warnings (a planted 0.9 mm silk text is caught).
     - A rebuild of the eye board gave a different `.kicad_pcb` (footprint order in the file changed; copper was not compared) with the same BOM and CPL. Every rebuild goes through the gates, so this does not matter for correctness.
     - Drill files are now split into PTH and NPTH (`--excellon-separate-th`), so unplated holes cannot be plated by a CAM that ignores comments; an empty NPTH file is dropped. Jack board drills checked: 12 vias 0.30, 8 pins 0.914 plated; 2x 3.30 pegs and 2x 2.20 M2 unplated.
     - Through-hole pins join the planes through thermal spokes (decision for all boards); vias and SMD pads stay solid.
   - ~~**USB upper voltage**~~ Up to 5.5 V is allowed (Type-C R1.4, PD vSafe5V 4.75-5.5 V), above the SK9822's 5.3 V. **The main board needs an LED-rail limit**; cut-off or clamp is a user decision (spec 4.4, 8).
   - ~~**JLC capabilities**~~ Read 2026-11-29. `pcbtools.RULES` already had margin on track, space and vias. Tightened in the project rules: hole clearance 0.30 mm (JLC PTH-to-track minimum 0.28), annular ring 0.15 mm, silkscreen text 1.0 mm. The eye board still passes DRC under the new rules.
   - ~~Read the SK9822 (C2829089) datasheet~~ Done 2026-11-29: 5.0 x 5.4 mm, VDD 4.0-5.3 V, 17 mA constant-current per channel, 27 kHz PWM, own footprint needed (spec 4.2).
   - **No breadboard** (user decision, 2026-11-29). Breadboard-dependent values are settled with margin, and the first order of 5 is the test article:
     - ~~Far-end LED voltage~~ Decided 2026-11-29 with the advisor: 5 V direct on the cable, no 9 V path; firmware caps LED current from a VBUS reading (spec 4.4).
     - ~~**Attenuator**~~ Studio monitor headphones (user, 2026-11-29): V_max = 0.15 V rms, ratio 0.14, with footprints for 0.45 V and 0.045 V. Firmware starts at -30 dB (spec 4.5).
     - ~~**Heat**~~ Firmware cap of 0.5 W average per eye by default, 1 W maximum, vented pods (spec 4.2).
     - **Design-in options:** add solder-free adjustment points where cheap, such as 0 Ω jumper and resistor-option footprints that JLC populates per the BOM. Applies to the main board (step 3).
   - ~~**User decisions**~~ 2026-11-29: LED-rail limit is a cut-off (overvoltage lockout at about 5.3 V, firmware reports it); studio monitor headphones; jack board as its own JLC order.
   - **JLC assembly** (capabilities page, 2026-11-29): Economic PCBA takes single boards from 10 x 10 mm with no edge rails, and assembles through-hole parts by wave soldering. Still to check on the order page: whether Economic covers 4-layer boards (eye and jack boards; the main board is Standard PCBA anyway because the ESP32 module is "Standard only") and the rule for the RJ45 overhanging the board edge. JLC stock checked 2026-11-29: C385834 99,351, C7519 46,730.
3. **Single source of truth:** one `netlist.csv` per board, one row per pin, with the LCSC C-number and datasheet page. Every part must be stocked, purchasable and JLC-assemblable (THT connectors included). No `C9900…` listings.
   - ~~**Main board netlist**~~ Done 2026-11-29: `rev2/main/netlist.csv`, **generated** by `rev2/main/gen_netlist.py` (edit the script, never the CSV). 105 parts (100 fitted), 345 pins, 67 nets, 20 no-connect pins. Part choices, stock and the pin map are in spec section 5; datasheets are in `rev2/datasheets/`.
   - User decisions (2026-11-29): **TPA6138A2** instead of the TPA6132A2 (JLC had 2), and the **LED cut-off band 5.25-5.45 V plus a firmware cut-off at 5.30 V** (spec 4.4).
   - Fixes from the advisor review, applied: CC sense through 100 kΩ (an unpowered ESP32 would clamp CC and look like Ra); AUXOFF as `LED_PG` on IO41, because FLT does not report OVLO; 10.1 kΩ 0.1 % to hit the approved band; LDOO gets 10 µF + 0.1 µF per the DAC's figure 33; DAC charge-pump caps on the 0603 25 V part.
   - **Empty net = no connect.** `pcbtools.place()` leaves such pads unconnected and `verify_netlist.py` expects `N/C` for them. The eye and jack boards still verify clean (read-only check). A planted-fault test of the empty-net path is due in step 5.
   - `tools/check_netlist.py <csv>`: one value/footprint/C-number per ref, pin set = footprint pad names, single-pin nets listed, every fitted part has a real C-number, and a generated CSV equals a fresh run of its generator. Planted faults (missing pin row, `C9900` number, hand edit, lonely net) are caught. Eye and jack CSVs pass too.
   - ~~**Schematic PDF**~~ Done 2026-11-29. `tools/gen_schematic.py <board>` draws `<board>/schematic/<board>.kicad_sch` from the CSV: one box symbol per part, a global label on every pin, no-connect flags on empty nets, no wires, one sheet per `section` (a new CSV column set by `section()` in the generator; eye and jack have one sheet).
     - `tools/check_schematic.py <board>` exports kicad-cli's own netlist and diffs every pin's net plus each part's value, footprint, LCSC number and DNP flag against the CSV. It also runs ERC and writes the PDF.
     - Main: 345 pins, 105 parts, 0 differences; eye and jack also 0.
     - Planted faults: U2 pin 5 relabelled +5V and a wrong footprint are caught by the diff. A dropped no-connect flag is not visible in a netlist, so the ERC gate was added, and it catches it. The only ERC warnings left are the library-table ones (the symbols live in the file), and those are filtered.
     - `make_board.sh` now runs `check_netlist`, `gen_schematic` and `check_schematic` before the build. A jack rebuild passed every gate.
4. **Footprints:** check each against the exact part's datasheet drawing (land pattern, pad numbers, pin 1). Highest risk: USB-C, RJ45, 3.5 mm jack, EC11 and SK9822 pad order. Main board items:
   - ~~**Blocker: 3.5 mm jack J3 (PJ-320D-4A).**~~ Done 2026-11-29: drawing pads 1/2/3/4 = S/T/R1/R2.
     - Pads 2-4: plug depth against a TRRS plug drawing (Same Sky SP-3544). Pad 1 vs 2: depth can't tell, the drawing's own schematic does; a first-article continuity check is in spec 6. KiCad's names agree. A user-made flux.ai part disagrees on pads 2-4 and fails the depth check. Evidence is in spec 5.
     - New footprint `rev2:Jack_3.5mm_PJ-320D-4A_Horizontal`: KiCad geometry, which matches the drawing exactly, with the peg holes cut from 1.6 to 1.2 mm (drawing: 0.75 mm pegs, 1.00 mm holes; EasyEDA 1.2).
     - Expected CPL correction +90° (EasyEDA orientation). `jlc_outputs.py` has no per-part correction table yet; add one when the main board CPL is first written.
   - **Second source for the remaining parts:** the EasyEDA API answers plain curl (`curl -A curl/8.7.1 "https://easyeda.com/api/products/<C-number>/components?version=6.4.19.5"`); a browser user agent gets a 403. Each footprint's `PAD~` records hold the pad number, position and size, in units of 10 mil.
   - ~~To draw: `rev2:TI_RPW0010A_VQFN-HR-10_2x2mm` (U2, U3) and `rev2:L_Sunlord_SWPA4020S` (L1).~~ Done 2026-11-29; evidence in spec 5.
     - Both are written by `tools/gen_footprints.py`: edit the script, not the `.kicad_mod` files.
     - RPW0010A comes from TI p73/p74. All copper gaps are 0.20 mm; the mask opening is +0.025 mm, leaving a 0.15 mm web (JLC minimum 0.10). Paste is per TI: pads 5/6 at 82 % through numberless paste-only pads, corners at 93 % (measured). EasyEDA agrees on numbering and handedness.
     - SWPA4020S uses Sunlord's own land pattern (1.1 x 3.7 mm at ±1.5), not EasyEDA's larger one.
     - A scratch board with U2, U3 and L1 passed autoroute, DRC 0/0/0 and `verify_netlist.py`. That shows paste-only pads don't upset `place()`, the IPC-D-356 check or Freerouting.
     - Expected CPL corrections: U2, U3 and L1 0°; J3 +90°.
     - Fixed: `drc_summary.py` crashed (TypeError) instead of printing the list when there were unconnected items. It still exited non-zero, so the gate held.
   - ~~To confirm from drawings: EC11E18244A5, SMF5.0A, USB-C.~~ Done 2026-11-29; evidence in spec 5.
     - USB-C: the HRO layout and pin table match KiCad's pad names and geometry. The footprint is kept as it is (rear slot 1.2 mm against the drawing's 1.4, the same as EasyEDA).
     - SMF5.0A: band = cathode = pad 1. New `rev2:D_SOD-123FL_MDD` uses MDD's 1.2 mm pads at 3.2 mm.
     - EC11E18244A5: has the switch, and its pin names and handedness are confirmed. New `rev2:RotaryEncoder_Alps_EC11E18244A5` puts the mounting slots at Alps's 11.0 mm (KiCad has 11.2).
     - TS-1187A buttons: the XKB drawing joins A-B (top row) and C-D (bottom row), the same as KiCad's pads 1 and 2. EasyEDA's symbol looks the other way and was misleading.
     - **Step 4 done.** Every main-board footprint is now either a KiCad footprint checked against the maker's drawing or a rev2 footprint drawn from it. The remaining stock KiCad footprints are standard packages (0402/0603/0805, SOT-23, SOIC, TSSOP, the ESP32 module and JST): their pin 1 is checked when they are placed, in step 5.
5. **Layout:**
   - Place by partition: power entry, audio, LED, MCU and antenna keep-out.
   - Route by hand (script) and lock the critical nets: LED supply and return, USB pair, audio path, decoupling. Then autoroute the rest.
   - Check against a written layout checklist, because DRC passes noisy boards.
6. **Independent verification:** extract pad-to-net from the finished `.kicad_pcb` and diff it against `netlist.csv`. Re-render the Gerbers. Check each BOM C-number against its value. Render 3D views.
7. **Package:** `rev2/manufacturing/<board>/` with Gerbers zip, BOM and CPL in JLC format, a schematic PDF and an order sheet (layers, thickness, finish, quantities).
8. **Enclosure and eye pods** around the real boards.
