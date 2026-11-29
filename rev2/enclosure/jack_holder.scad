// ============================================================
// Rev 2 jack-board holder: tray + cover around rev2/jack (28 x 22.2 mm),
// threaded onto the goggle strap at the temple
// ============================================================
// Same construction as the box (common.scad): board in a pocket, pegs through
// the two M2 holes, two plain supports under the board's far corners, lid posts
// over all four, cover clicked onto a rabbet.
//
// The RJ45 faces back along the strap (cable to the box); the JST cable to the
// left eye leaves through a notch in the opposite wall. The tray floor is a
// two-slot strap slider: the strap goes down through one slot, under the tray
// and up through the other. Slots are vertical holes, so nothing bridges.
//
// Strain relief: zip-tie the Cat6 cable to the strap 30-40 mm behind the holder,
// so a tug pulls on the strap, not on the RJ45 latch and the board.
//
// Parts: tray | cover | assembly | check
// Print (PETG): tray floor down; cover lid down (exported flipped).
// ============================================================

include <common.scad>

part  = "assembly";
plant = false;

g      = 0.3;
w      = 2.2;
fl     = 2.4;               // floor = strap slider plate
lt     = 1.6;
r_out  = 2.5;
r_in   = 0.5;               // board corners taken as square (pocket corner clears a sharp corner)
zf     = -jack_t - 3.0;
zl     = 12.6 + 1.2;
rab_h  = 2.0;
rab_w  = 1.0;
det_z  = -1.0;
det_len = 14;

strap_w = 40;               // MEASURE the goggle strap
strap_t = 2.0;              // MEASURE (slot is strap_t + 1.5)
slot_l  = strap_w + 1.5;
slot_t  = strap_t + 1.5;
bar     = 3.5;              // outer bars the strap lies on

J1 = part(jack_parts, "J1");    // RJ45
J2 = part(jack_parts, "J2");    // JST SH
supports = [[1.4, 21.0], [26.6, 21.0]];    // far corners, clear of C1 and U1 (check)
notch_w = 8.5;

// tray outer extent (board frame)
ox0 = -g - w;  ox1 = jack_w + g + w;
oy0 = -g - w;  oy1 = jack_h + g + w;
cx  = jack_w / 2;
plate_x = max(ox1 - ox0, slot_l + 2 * 2.5);
plate_y0 = oy0 - slot_t - bar;
plate_y1 = oy1 + slot_t + bar;

module conn_cuts() {
    f = J1[5];
    translate([f[0] - 0.3, -30, 0]) cube([f[2] - f[0] + 0.6, 30 + 0.5, J1[7] + 0.4]);
    // JST cable notch, open at the cover's bottom edge
    translate([J2[2] - notch_w/2, jack_h - 1, -eps]) cube([notch_w, 10, 4.0]);
}

module plugs() {
    translate([J1[2] - 5.9, J1[5][1] - 25, 1.5]) cube([11.8, 25, 8.2]);
    jst_plug();
}

module board_bare() {
    board_slab(jack_w, jack_h, jack_t, 0, jack_holes);
    bodies(jack_parts);
    leads(jack_tht, jack_t);
}
module board_and_parts() { board_bare(); plugs(); }
// the JST cable is plugged in before the cover goes on; the RJ45 cable after
module jst_plug() { translate([J2[2] - 3.2, J2[5][3], 0.1]) cube([6.4, 14, 3.3]); }

module tray() {
    difference() {
        union() {
            tray_shell(jack_w, jack_h, g, w, fl, zf, r_out, r_in, rab_h, rab_w);
            // strap slider plate under the tray
            translate([cx - plate_x/2, plate_y0, zf - fl]) linear_extrude(fl)
                rr(0, 0, plate_x, plate_y1 - plate_y0, 2.0);
        }
        conn_cuts();
        for (y = [oy0 - slot_t, oy1]) translate([cx - slot_l/2, y, zf - fl - 1]) cube([slot_l, slot_t, fl + 2]);
    }
    standoffs(jack_holes, zf, jack_t);
    for (s = supports) translate([s[0], s[1], zf - eps]) cylinder(d = 2.4, h = -zf - jack_t + eps);
    detent_bumps(jack_w, jack_h, g, w, rab_w, det_z, det_len);
    if (plant) translate([12, 16, 0]) cube([4, 4, 1]);
}

module cover() {
    difference() {
        union() {
            cover_shell(jack_w, jack_h, g, w, zl, lt, r_out, r_in, rab_h, rab_w);
            hold_tubes(jack_holes, zl);
            for (s = supports) translate([s[0], s[1], 1.5]) cylinder(d = 2.4, h = zl - 1.5 + eps);
        }
        conn_cuts();
        // the JST cable is in place when the cover goes on: open its notch down through the skirt
        translate([J2[2] - notch_w/2, jack_h - 1, -rab_h - 1]) cube([notch_w, 10, rab_h + 1 + 4.0]);
        detent_grooves(jack_w, jack_h, g, w, rab_w, det_z, det_len);
    }
}

if (part == "tray")  translate([0, 0, fl - zf]) tray();
if (part == "cover") translate([0, 0, zl + lt]) rotate([180, 0, 0]) cover();   // flipped, not mirrored
if (part == "assembly") {
    color("dimgray") tray();
    color("darkgreen") board_slab(jack_w, jack_h, jack_t, 0, jack_holes);
    color("orange", 0.6) bodies(jack_parts);
    color("slategray", 0.45) cover();
    color("gold", 0.4) plugs();
}
if (part == "check") {
    intersection() {
        union() { tray(); cover(); }
        board_and_parts();
    }
    intersection() { tray(); cover(); }
    for (dz = [0.5 : 0.5 : zl + rab_h + 2])
        intersection() { translate([0, 0, dz]) cover(); union() { board_bare(); jst_plug(); } }
}
