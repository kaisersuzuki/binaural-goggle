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
1. **Toolchain pilot on the eye board.** Checked 2026-11-29: KiCad 10.0.8 `kicad-cli` and headless `pcbnew` work through the bundled Python (`/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3`). OpenJDK 25 is present for Freerouting. Run netlist, placement, routing, DRC with JLC rules, Gerbers/drill/BOM/CPL end to end.
2. **Close open spec items:**
   - Read the SK9822 (C2829089) datasheet: confirm it is the 5050 RGB LED, and get pinout, minimum supply and PWM rate.
   - **No breadboard** (user decision, 2026-11-29). Settle the breadboard-dependent values with margin, and treat the first order of 5 as the test article:
     - **Far-end LED voltage:** 5 V over the cable is marginal (spec 4.4). Evaluate a USB-C PD sink requesting 9 V, carrying 9 V on the cable with a small 5 V buck on each eye board, falling back gracefully on 5 V-only sources. Decide with the advisor.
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
