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
1. ~~**Toolchain pilot on the eye board.**~~ Done 2026-11-29. `rev2/tools/make_eye.sh` runs netlist → placement → scripted power → Freerouting → DRC; `jlc_outputs.py` writes Gerbers, drill, BOM and CPL; `verify_netlist.py` diffs the board against `netlist.csv`. What the pilot proved and decided:
   - **Freerouting 2.5.0** (`~/.local/share/freerouting/`) runs headless in seconds. It routes signals only. Power is drawn and locked by script (pad → track → via → plane), because Freerouting mishandles plane nets. `autoroute.py` patches the DSN: inner layers become power layers, and plane nets are removed.
   - **DRC gate:** kicad-cli reads its rules from the `.kicad_pro`, so `pcbtools.write_project_rules()` writes the JLC rules there on every save. A planted short makes kicad-cli exit non-zero. Tracks at 0.15 mm and gaps at 0.152 mm fail under the defaults and pass once the rules are written, which shows they are loaded.
   - **Netlist check:** pad nets come from kicad-cli's IPC-D-356 export, a separate code path from the build script. A planted wrong net is caught. Together with zero unconnected items in DRC, a clean result means the copper matches `netlist.csv`.
   - **Pipeline failure lesson:** a crashed build step inside a shell pipe went unnoticed and DRC ran on a stale board. All scripts now run with `set -euo pipefail`.
   - **Schematic PDF:** to be generated from `netlist.csv` as a KiCad schematic with a net label on every pin (no wires). kicad-cli then exports the PDF and also its own netlist, which gives a third cross-check. Not built yet; do it with step 3.
   - **CPL rotation:** JLC's zero orientation for the SK9822 (C2829089) and the JST SM04B are unknown. Check pin 1 against the chamfer, and the connector openings, in JLC's placement preview, and correct the rotation in `jlc_outputs.py` if needed.
   - **Eye board result:** 34 mm round, 4 layers (L2 GND, L3 +5V), single-sided assembly, JST IN and OUT only. All 7 LEDs share one orientation; the chain runs row by row. DRC: 0 errors, 0 warnings, 0 unconnected. JST jumper cables must be pin 1 to pin 1.
   - **Gerber check:** the zip parsed with gerbonara has all 11 layers, the outline and 38 drills at 0.3 mm. The inner planes are filled, with clearance rings only around foreign-net vias.
   - **One entry point:** `rev2/tools/make_eye.sh` runs build → autoroute → DRC → netlist check → JLC files and stops on any failure. Both gates (kicad-cli and `drc_summary.py`) exit non-zero on a planted short.
   - **Goggle-end RJ45 (user decision, 2026-11-29):** no soldering anywhere. A stock patch cable runs from the box to a small **jack board** at the temple (spec 4.3a), which feeds the left eye over JST-SH. The cable pads and ID resistor moved off the eye board.
2. **Close open spec items:**
   - **Jack board:** read the C385834 RJ45 drawing (footprint, pin numbering, that it has no magnetics), then build it with the eye-board pipeline. Panelise it with the eye boards or order it separately.
   - **USB upper voltage:** confirm the USB Type-C vSafe5V maximum (believed 5.5 V) against the SK9822's 5.3 V maximum; if needed, add an LED-rail limit to the main board (spec 4.4).
   - **JLC capabilities:** read the current JLC 4-layer rules page and confirm the values in `pcbtools.RULES` before step 5.
   - ~~Read the SK9822 (C2829089) datasheet~~ Done 2026-11-29: 5.0 x 5.4 mm, VDD 4.0-5.3 V, 17 mA constant-current per channel, 27 kHz PWM, own footprint needed (spec 4.2).
   - **No breadboard** (user decision, 2026-11-29). Settle the breadboard-dependent values with margin, and treat the first order of 5 as the test article:
     - ~~Far-end LED voltage~~ Decided 2026-11-29 with the advisor: 5 V direct on the cable, no 9 V path; firmware caps LED current from a VBUS reading (spec 4.4).
     - **Attenuator:** pick the hardware volume ceiling from headphone sensitivity data covering 16-300 Ω headphones, with the digital volume defaulting low.
     - **Heat:** conservative firmware cap on average power per eye, and vented pods.
     - **Design-in options:** add solder-free adjustment points where cheap, such as 0 Ω jumper and resistor-option footprints that JLC populates per the BOM.
3. **Single source of truth:** `rev2/netlist.csv`, one row per pin, with the LCSC C-number and datasheet page. Every part must be stocked, purchasable and JLC-assemblable (THT connectors included). No `C9900…` listings.
4. **Footprints:** check each against the exact part's datasheet drawing (land pattern, pad numbers, pin 1). Highest risk: USB-C, RJ45, 3.5 mm jack, EC11, the TPA6132A2 WQFN thermal pad, and SK9822 pad order.
5. **Layout:**
   - Place by partition: power entry, audio, LED, MCU and antenna keep-out.
   - Route by hand (script) and lock the critical nets: LED supply and return, USB pair, audio path, decoupling. Then autoroute the rest.
   - Check against a written layout checklist, because DRC passes noisy boards.
6. **Independent verification:** extract pad-to-net from the finished `.kicad_pcb` and diff it against `netlist.csv`. Re-render the Gerbers. Check each BOM C-number against its value. Render 3D views.
7. **Package:** `rev2/manufacturing/<board>/` with Gerbers zip, BOM and CPL in JLC format, a schematic PDF and an order sheet (layers, thickness, finish, quantities).
8. **Enclosure and eye pods** around the real boards.
