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
2. **Close open spec items.** Done 2026-11-29 except the user decisions at the end.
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
     - **Attenuator (open, needs the user's headphones):** one ceiling cannot suit 16-300 Ω, since sensitivity spans about 40 dB. Two options as footprints: 0.45 V rms (about 90 dB SPL on an HD 600) or 0.045 V rms (for earbuds and in-ears; proposed default until the user answers). Firmware starts at -30 dB either way (spec 4.5).
     - ~~**Heat**~~ Firmware cap of 0.5 W average per eye by default, 1 W maximum, vented pods (spec 4.2).
     - **Design-in options:** add solder-free adjustment points where cheap, such as 0 Ω jumper and resistor-option footprints that JLC populates per the BOM. Applies to the main board (step 3).
   - **Open user decisions:** the LED-rail limit type; the headphones, which set the attenuator ceiling; and whether the jack board is a separate JLC order (recommended) or panelised with the eye boards.
   - **JLC assembly** (capabilities page, 2026-11-29): Economic PCBA takes single boards from 10 x 10 mm with no edge rails, and assembles through-hole parts by wave soldering. Still to check on the order page: whether Economic covers 4-layer boards, the rule for the RJ45 overhanging the board edge, and JLC (not LCSC) stock for C385834 and C7519.
3. **Single source of truth:** `rev2/netlist.csv`, one row per pin, with the LCSC C-number and datasheet page. Every part must be stocked, purchasable and JLC-assemblable (THT connectors included). No `C9900…` listings.
4. **Footprints:** check each against the exact part's datasheet drawing (land pattern, pad numbers, pin 1). Highest risk: USB-C, RJ45, 3.5 mm jack, EC11, the TPA6132A2 WQFN thermal pad, and SK9822 pad order.
5. **Layout:**
   - Place by partition: power entry, audio, LED, MCU and antenna keep-out.
   - Route by hand (script) and lock the critical nets: LED supply and return, USB pair, audio path, decoupling. Then autoroute the rest.
   - Check against a written layout checklist, because DRC passes noisy boards.
6. **Independent verification:** extract pad-to-net from the finished `.kicad_pcb` and diff it against `netlist.csv`. Re-render the Gerbers. Check each BOM C-number against its value. Render 3D views.
7. **Package:** `rev2/manufacturing/<board>/` with Gerbers zip, BOM and CPL in JLC format, a schematic PDF and an order sheet (layers, thickness, finish, quantities).
8. **Enclosure and eye pods** around the real boards.
