// ============================================================
// Rev 2 control box: tray + cover + knob around rev2/main (70 x 50 mm)
// ============================================================
// Board data: boards.scad (generated from main/main.kicad_pcb). Board frame as in
// common.scad: board lower-left corner, y up, z = 0 on the component side.
//
// Retention, no screws or inserts:
//   - board in a pocket in the tray (0.3 mm gap): plug push/pull goes into the walls
//   - 4 standoffs with 1.9 mm pegs through the M2 holes locate it
//   - lid tubes over the pegs keep it from lifting (1.5 mm design gap, v11.2 lesson)
//   - cover clicks onto the tray over a rabbet with detent bumps on the long sides
// Connector openings are notches in the cover's front wall, open at the bottom,
// sized for the mated plug overmold, not just the receptacle.
//
// Parts: tray | cover | knob | assembly | check | fit_coupon
// Print (QIDI Q2, PETG): 0.2 mm layers, 4 walls, no supports.
//   tray floor down; cover lid down (exported flipped); knob top down.
// ============================================================

include <common.scad>

part  = "assembly";
plant = false;          // gate self-test: plant a collision, the check must then fail
drop_cuts = true;       // gate self-test: false = cover cannot drop past the jack barrel, the sweep must fail

socket_cut = true;      // gate self-test: false = no opening for the expansion plug, the check must fail

// ── shell ────────────────────────────────────────────────────
g       = 0.3;           // board edge to pocket wall
w       = 2.2;           // wall
fl      = 2.0;           // floor
lt      = 2.0;           // lid
r_out   = 3.0;
r_in    = 1.0 + g;       // board corner radius 1.0 (spec 5)
zf      = -main_t - 3.0; // floor top: leads reach lead_len (2.5) below the board
zl      = 12.6 + 1.2;    // lid underside: RJ45 (tallest, 12.6) + 1.2
rab_h   = 2.0;
rab_w   = 1.0;
det_z   = -1.0;
det_len = 30;

// ── knob (Alps EC11E18244A5: body 4.5, boss dia 7 to 11.5, D-shaft dia 6
//    flat 4.5 across, shaft tip 24.5 above the board, flat on the top 10 mm,
//    push travel 1.5 +-0.5) ───────────────────────────────────
knob_c     = circ(main_circles, "SW3");      // shaft centre from the Fab outline
shaft_tip  = 24.5;
knob_d     = 20;
knob_lift  = 2.5;          // knob bottom above the lid top: max travel 2.0 (1.5 +-0.5) + 0.5 margin
knob_z0    = zl + lt + knob_lift;
knob_bore  = 6.1;          // tune with fit_coupon
knob_flat  = 1.5 + 0.05;   // shaft flat 1.5 deep (6.0 - 4.5); bore flat at r - this
knob_top_t = 2.0;
knob_h     = shaft_tip + 0.5 - knob_z0 + knob_top_t;
shaft_hole = 7.6;

// ── lid features ─────────────────────────────────────────────
led    = part(main_parts, "D2");
sw1    = circ(main_circles, "SW1");
sw2    = circ(main_circles, "SW2");

// ── connectors (positions from the board file) ───────────────
J1 = part(main_parts, "J1");   // USB-C
J2 = part(main_parts, "J2");   // RJ45
J3 = part(main_parts, "J3");   // 3.5 mm jack
usb_cz   = 1.63;               // mouth centre above the board (HRO: shell 3.26 tall)
usb_om   = [12.4, 6.6, 3.0];   // plug overmold opening w, h, corner r (common USB-C overmolds 12 x 6.5)
jack_cz  = [2.5, 3.6];         // barrel centre range: dia 5 on the board .. body 6.1 tall
jack_r   = 2.9;                // barrel dia 5.0 + 0.8
J4 = part(main_parts, "J4");   // expansion socket (JST-SH, right wall)
sock_plug = [6.4, 3.3];        // plug envelope w, h (SH housing about 5 x 3, plus wires)
sock_open = [9.0, 4.6];        // opening w, h: room to push the plug home with a fingernail
sock_z0   = -0.3;              // opening bottom, just under the board top
jack_om  = 5.25;               // plug overmold up to dia 10.5

module conn_cuts() {
    // RJ45: the face outline + 0.3, through the wall
    f2 = J2[5];
    translate([f2[0] - 0.3, -30, 0]) cube([f2[2] - f2[0] + 0.6, 30 + 0.5, J2[7] + 0.4]);
    // USB-C: receptacle through the wall, then the overmold from the face outward
    f1 = J1[5];
    translate([f1[0] - 0.25, -30, -eps]) cube([f1[2] - f1[0] + 0.5, 30 + 0.5, J1[7] + 0.25]);
    translate([J1[2], f1[1] + eps, usb_cz]) rotate([90, 0, 0]) linear_extrude(30)
        rr(-usb_om[0]/2, -usb_om[1]/2, usb_om[0]/2, usb_om[1]/2, usb_om[2]);
    // 3.5 mm jack: barrel slot, then overmold counterbore from the barrel face outward
    hull() for (z = jack_cz) translate([J3[2], 0.5, z]) rotate([90, 0, 0]) cylinder(r = jack_r, h = 31);
    hull() for (z = jack_cz) translate([J3[2], J3[5][1] + eps, z]) rotate([90, 0, 0]) cylinder(r = jack_om, h = 30);
}

// Expansion socket: opening through the right wall, wider on the outside.
module socket_cut_() {
    yc = (J4[5][1] + J4[5][3]) / 2;
    if (socket_cut) {
        translate([main_w - 0.5, yc - sock_open[0]/2, sock_z0]) cube([30, sock_open[0], sock_open[1]]);
        translate([main_w + g + w - 1.0, yc - sock_open[0]/2 - 1, sock_z0]) cube([30, sock_open[0] + 2, sock_open[1] + 1]);
    }
}

// Cover only: the cover is lowered over a board whose jack barrel (2 mm) and
// USB-C shell (1 mm) stand proud of the board edge, so their openings must be open
// straight down through the wall and the skirt, full width. This also removes the
// skirt sliver (0.33 mm) that would be left under the USB-C overmold opening.
module cover_drop_cuts() {
    if (drop_cuts) {
        translate([J3[2] - jack_r, -30, -rab_h - 1]) cube([2 * jack_r, 30 + 0.5, rab_h + 1 + jack_cz[1]]);
        translate([J1[2] - usb_om[0]/2, -30, -rab_h - 1]) cube([usb_om[0], 30 + J1[5][1], rab_h + 1 + usb_cz]);
    }
}

// Mated-plug envelopes, for the assembly view.
module plugs() {
    f2 = J2[5];
    translate([J2[2] - 5.9, f2[1] - 25, 1.5]) cube([11.8, 25, 8.2]);
    translate([J1[2], J1[5][1] - 0.2, usb_cz]) rotate([90, 0, 0]) linear_extrude(25)
        rr(-6, -3.25, 6, 3.25, 3.0);
    translate([J3[2], J3[5][1] - 0.2, 3.0]) rotate([90, 0, 0]) cylinder(d = 10, h = 25);
    translate([J4[5][2] + 0.1, (J4[5][1] + J4[5][3])/2 - sock_plug[0]/2, 0.05]) cube([25, sock_plug[0], sock_plug[1]]);
}

// ── bodies the check uses ────────────────────────────────────
module encoder_model() {
    f = part(main_parts, "SW3")[5];
    translate([f[0], f[1], 0]) cube([f[2] - f[0], f[3] - f[1], 4.5]);
    translate([knob_c[1], knob_c[2], 0]) {
        cylinder(d = 7, h = 11.5);
        cylinder(d = 6, h = shaft_tip);
    }
}
module jack_model() {
    f = J3[5];
    translate([f[0], 0, 0]) cube([f[2] - f[0], f[3], J3[7]]);
    hull() for (z = jack_cz) translate([J3[2], eps, z]) rotate([90, 0, 0]) cylinder(r = 2.5, h = -f[1]);
}
module board_bare() {
    board_slab(main_w, main_h, main_t, 1.0, main_holes);
    bodies(main_parts, skip = ["SW3", "J3"]);
    encoder_model();
    jack_model();
    leads(main_tht, main_t);
}
module board_and_parts() { board_bare(); plugs(); }

// ============================================================
module tray() {
    difference() {
        tray_shell(main_w, main_h, g, w, fl, zf, r_out, r_in, rab_h, rab_w);
        conn_cuts();
        socket_cut_();
    }
    standoffs(main_holes, zf, main_t);
    detent_bumps(main_w, main_h, g, w, rab_w, det_z, det_len);
    if (plant) translate([25, 30, 0]) cube([4, 4, 2]);     // sits in the module: must be caught
}

module cover() {
    difference() {
        union() {
            cover_shell(main_w, main_h, g, w, zl, lt, r_out, r_in, rab_h, rab_w);
            hold_tubes(main_holes, zl);
            // status LED light tube, ends 0.5 above the default 2.0 part height
            translate([led[2], led[3], 2.5]) cylinder(d = 4.0, h = zl - 2.5 + eps);
            // pin guides over RESET (SW1) and BOOT (SW2), end 0.8 above the 1.5 mm actuators
            for (s = [sw1, sw2]) translate([s[1], s[2], 2.3]) cylinder(d = 4.0, h = zl - 2.3 + eps);
        }
        conn_cuts();
        socket_cut_();
        cover_drop_cuts();
        detent_grooves(main_w, main_h, g, w, rab_w, det_z, det_len);
        translate([knob_c[1], knob_c[2], zl - 1]) cylinder(d = shaft_hole, h = lt + 2);
        translate([led[2], led[3], 2.5 - eps]) cylinder(d = 2.0, h = zl + lt);
        for (s = [sw1, sw2]) translate([s[1], s[2], 2.3 - eps]) cylinder(d = 1.6, h = zl + lt);
        // vents in the back wall, right half (buck converter and module end)
        for (x = [52 : 3 : 66]) translate([x, main_h + g - 1, 3]) cube([1.5, w + 2, zl - 6]);
    }
}

module knob2d_bore() {
    intersection() {
        circle(d = knob_bore, $fn = 48);
        translate([-knob_bore, -knob_bore]) square([2*knob_bore, knob_bore + knob_bore/2 - knob_flat]);
    }
}
// Knob in its own frame: bottom at z = 0, bore up the axis.
module knob_local() {
    difference() {
        cylinder(d = knob_d, h = knob_h, $fn = 96);
        translate([0, 0, -eps]) linear_extrude(knob_h - knob_top_t + eps) knob2d_bore();
        // grip flutes
        for (a = [0 : 15 : 359]) rotate(a) translate([knob_d/2 + 0.3, 0, 1.5]) cylinder(d = 1.6, h = knob_h, $fn = 12);
        // pointer dimple on the top
        translate([0, knob_d/2 - 3, knob_h - 0.6]) cylinder(d = 1.6, h = 1, $fn = 16);
        translate([0, 0, -eps]) cylinder(d1 = knob_bore + 1.0, d2 = knob_bore, h = 0.5);   // lead-in
    }
}
module knob_placed(pressed = false) {
    translate([knob_c[1], knob_c[2], knob_z0 - (pressed ? 2.0 : 0)]) knob_local();   // 2.0 = travel 1.5 + tolerance 0.5
}

// Fit coupon: one corner of the tray (pocket + standoff H4 + front wall with
// the USB-C notch) and three knob bores (-0.1 / nominal / +0.1).
module fit_coupon() {
    intersection() {
        tray();
        translate([45, -10, zf - fl - 1]) cube([35, 22, 20]);
    }
    for (i = [-1 : 1]) translate([10 + i * 12, 30, zf - fl]) difference() {
        cylinder(d = 10, h = 8);
        translate([0, 0, 1.5]) linear_extrude(8) offset(delta = 0.1 * i / 2) knob2d_bore();
        // i + 2 notches on the rim mark the bore: 1 = -0.1, 2 = nominal, 3 = +0.1
        for (n = [0 : i + 1]) rotate(n * 20) translate([4.6, -0.5, 6]) cube([1, 1, 3]);
    }
}

// ============================================================
if (part == "tray")   translate([0, 0, fl - zf]) tray();
if (part == "cover")  translate([0, 0, zl + lt]) rotate([180, 0, 0]) cover();   // flipped, not mirrored
if (part == "knob")   translate([0, 0, knob_h]) rotate([180, 0, 0]) knob_local();
if (part == "fit_coupon") translate([0, 0, fl - zf]) fit_coupon();
if (part == "assembly") {
    color("dimgray") tray();
    color("darkgreen") board_slab(main_w, main_h, main_t, 1.0, main_holes);
    color("orange", 0.6) bodies(main_parts, skip = ["SW3", "J3"]);
    color("silver") { encoder_model(); jack_model(); }
    color("slategray", 0.45) cover();
    color("black") knob_placed();
    color("gold", 0.4) plugs();
}
// Clearance check: overlap between the enclosure and the board, parts, leads,
// and the knob pushed down. Empty = no collision (OpenSCAD then reports
// "Current top level object is empty." and exports nothing).
if (part == "check") {
    // seated: printed parts against the board, parts, leads, plugs, pushed knob; and each other
    intersection() {
        union() { tray(); cover(); }
        union() { board_and_parts(); knob_placed(pressed = true); }
    }
    intersection() { tray(); cover(); }
    // assembly: the cover lowered onto the fitted board (no plugs, no knob yet)
    for (dz = [0.5 : 0.5 : zl + rab_h + 2])
        intersection() { translate([0, 0, dz]) cover(); board_bare(); }
}
