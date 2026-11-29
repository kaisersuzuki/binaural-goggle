// ============================================================
// Rev 2 eye pod + lens plate, around rev2/eye (34 mm round board)
// ============================================================
// The goggle's lens pops out and the space behind it is under 20 mm (user,
// 2026-11-29), so the lens is replaced by a printed plate and the pods sit in
// front of it: LEDs face the eye, the diffuser sits in the pod's rear end, just
// behind the plate, and the board is at the front, covered by a vented cap.
//
// Pod frame: board centre at the origin, z = 0 on the LED face, +z towards the eye.
// The board's connector axis (J1 IN, J2 OUT) is the pod's y axis; the twist-lock
// lugs sit on the x axis, 180 degrees apart, so a pod fits the plate only with its
// connectors horizontal. Both pods go in the same way round, J1 (IN) towards the
// wearer's LEFT: left pod J1 to the left temple (jack board), J2 to the nose;
// right pod J1 to the nose (from the left pod's J2), J2 to the right temple, unused.
// The two lugs differ in width (30 and 20 degrees), so a pod enters the plate
// only this way round; the check proves both the right insertion and that a
// pod turned 180 degrees does not go in.
//
// Board capture: the board has no holes, so it sits in a 1.0 mm counterbore on
// the cup's front end, LED face on a ring from r 16.0 to 17.25 (no parts out
// there except the two JSTs, which get notches), and the cap holds it there.
//
// Parts: cup | cap | diffuser | plate | assembly | check | fit_coupon
//   -D d_diff=10 / 12.5 / 15   LED top to diffuser (spec 4.3: tune on the first article)
// Print (PETG): cup board end down (45-degree cone under the flange); cap end wall down; diffuser (WHITE) flat;
//   plate inner face down. Cup, cap and plate in the opaque colour.
// ============================================================

include <common.scad>

part   = "assembly";
plant  = false;
insert_flip = false;    // gate self-test: a pod turned 180 degrees must not go in
cap_notch   = true;     // gate self-test: false = no cable notches in the cap, the cap sweep must fail
d_diff = 12.5;          // LED top to diffuser inner face

// ── board ────────────────────────────────────────────────────
bd_r    = eye_w / 2;          // 17.0
bd_c    = [eye_w / 2, eye_h / 2];
led_h   = 1.6;                // SK9822
// ── cup ──────────────────────────────────────────────────────
bore_r  = 16.0;               // seat ring inner radius: every part except J1/J2 is inside it (check)
cb_r    = bd_r + 0.25;        // board counterbore
cb_d    = 1.0;
tube_or = 19.0;
notch_w = 8.5;                // JST notches (SH 4-pin plug about 6 wide)
notch_z = 3.8;                // header 2.9-3.0 tall
diff_t  = 1.0;
diff_r  = 16.6;               // diffuser counterbore (press fit, tune with fit_coupon)
// ── plate interface ──────────────────────────────────────────
plate_t = 1.2;                // lens-edge thickness in the frame groove: MEASURE the real lens
pad_t   = 1.2;                // stiff flat pad around each pod hole, outer face
pad_r   = 26;
fl_r    = 22;                 // flange; its 45-degree cone (fl_r - tube_or tall) must stay above the cap
fl_t    = 2.0;
lug_t   = 1.25;
lugs    = [[0, 20], [180, 30]];   // [angle in the pod frame, width in degrees]: unequal = keyed
lug_out = 1.6;
lug_gap = 0.15;
twist   = 30;                 // degrees from insert position to locked
// derived z stations
z_diff  = led_h + d_diff;                   // diffuser inner face
z_end   = z_diff + diff_t;                  // pod rear end (eye side)
z_lug0  = z_end - lug_t;
z_pin   = z_lug0 - lug_gap;                 // plate inner face
z_pout  = z_pin - plate_t - pad_t;          // pad outer face = flange face
z_fl0   = z_pout - fl_t;
// ── cap ──────────────────────────────────────────────────────
cap_gap  = 0.15;              // skirt to tube, radial
cap_wall = 1.6;
cap_t    = 1.6;
cap_in   = -eye_t - 0.2;      // end wall inner face: 0.2 mm axial play for the board
cap_len  = 3.5;               // skirt reaches z = +cap_len: below the flange cone at d_diff = 10 (cone from z 3.8)
det_zc   = 1.5;               // cap detent height
// ── lens plate (placeholder outline until the real lens is traced) ─
lens_svg = "";                // e.g. "lens_outline.svg": traced lens, mm, centred on the nose line
lens_w   = 180;
lens_h   = 88;
ipd      = 63;                // pupil distance: MEASURE
eye_y    = 0;                 // pod centre height above the lens centre line
nose_w   = 40;
nose_h   = 24;

// ── board model in the pod frame ─────────────────────────────
J1 = part(eye_parts, "J1");
J2 = part(eye_parts, "J2");
module eye_board() {
    translate([-bd_c[0], -bd_c[1], 0]) {
        translate([bd_c[0], bd_c[1], -eye_t]) cylinder(r = bd_r, h = eye_t, $fn = 128);
        bodies(eye_parts);
    }
}
// Mated JST SH plugs and their wires leaving radially, for the check.
module jst_plugs() {
    for (J = [J1, J2]) {
        s = J[3] > bd_c[1] ? 1 : -1;
        mouth = (s > 0 ? J[5][3] : J[5][1]) - bd_c[1];
        translate([-3.2, s > 0 ? mouth : mouth - 14, 0.1]) cube([6.4, 14, 3.3]);
    }
}

// ── cup ──────────────────────────────────────────────────────
module cup(det = true) {
    difference() {
        union() {
            translate([0, 0, -cb_d]) cylinder(r = tube_or, h = z_end + cb_d, $fn = 128);
            translate([0, 0, z_fl0]) cylinder(r = fl_r, h = fl_t, $fn = 128);
            // 45-degree cone under the flange, so the cup prints board end down unsupported
            translate([0, 0, z_fl0 - (fl_r - tube_or)]) cylinder(r1 = tube_or, r2 = fl_r, h = fl_r - tube_or + eps, $fn = 128);
            for (L = lugs) rotate(L[0]) translate([0, 0, z_lug0])
                rotate(-L[1]/2) rotate_extrude(angle = L[1], $fn = 128)
                    translate([tube_or - eps, 0]) square([lug_out, lug_t]);
        }
        // bore, board counterbore, diffuser counterbore
        translate([0, 0, -cb_d - 1]) cylinder(r = bore_r, h = z_end + cb_d + 2, $fn = 128);
        translate([0, 0, -cb_d - 1]) cylinder(r = cb_r, h = 1 + cb_d, $fn = 128);
        translate([0, 0, z_diff]) cylinder(r = diff_r, h = diff_t + 1, $fn = 128);
        // JST notches, open at the front end
        for (s = [-1, 1]) translate([-notch_w/2, s > 0 ? 8 : -tube_or - 8, -cb_d - 1])
            cube([notch_w, tube_or, notch_z + cb_d + 1]);
    }
    // cap detent bumps on the tube, 90 degrees from the notches
    if (det) for (a = [0, 180]) rotate(a) translate([tube_or - 0.25, 0, det_zc]) sphere(r = 0.6, $fn = 16);
    if (plant) translate([-1, 15.5, 0]) cube([2, 2, 1]);
}

// ── cap ──────────────────────────────────────────────────────
module cap() {
    ri = tube_or + cap_gap;
    difference() {
        translate([0, 0, cap_in - cap_t]) cylinder(r = ri + cap_wall, h = cap_len - cap_in + cap_t, $fn = 128);
        translate([0, 0, cap_in]) cylinder(r = ri, h = cap_len - cap_in + 1, $fn = 128);
        // JST notches, open at the skirt end
        if (cap_notch) for (s = [-1, 1]) translate([-notch_w/2, s > 0 ? 8 : -ri - cap_wall - 8, -0.5])
            cube([notch_w, ri + cap_wall, cap_len + 1]);
        // vents behind the board (the board blocks the light path to them)
        for (x = [-8 : 4 : 8]) translate([x - 0.8, -9, cap_in - cap_t - 1]) cube([1.6, 18, cap_t + 2]);
        // detent grooves
        for (a = [0, 180]) rotate(a) translate([ri - 0.1, 0, det_zc]) rotate([90, 0, 0])
            cylinder(r = 0.75, h = 6, center = true, $fn = 16);
    }
}

module diffuser() { cylinder(r = diff_r, h = diff_t, $fn = 128); }
module diffuser_placed() { translate([0, 0, z_diff]) diffuser(); }

// ── lens plate (in its own flat frame: inner face z = 0, pads on top) ─
module lens_outline() {
    if (lens_svg != "") import(lens_svg, center = true);
    else difference() {
        resize([lens_w, lens_h]) circle(d = 100, $fn = 128);
        translate([0, -lens_h/2]) polygon([[-nose_w/2, 0], [nose_w/2, 0], [nose_w/4, nose_h], [-nose_w/4, nose_h]]);
    }
}
// Hole in the plate's own frame (drawn with rotate(90) in plate()). on_plate()
// turns a pod angle alpha into plate angle 90 - alpha, i.e. hole angle psi = -alpha,
// so the notch for a lug at pod angle theta, entered `twist` degrees before its
// locked position, is drawn at psi = twist - theta. The plate-frame insertion check
// in part="check" uses on_plate() itself, so it tests the plate as assembled.
module pod_hole2d() {
    circle(r = tube_or + 0.25, $fn = 128);
    for (L = lugs) rotate(twist - L[0]) rotate(-L[1]/2 - 2)
        intersection() {
            circle(r = tube_or + lug_out + 0.4, $fn = 128);
            polygon([[0, 0], [60, 0], [60 * cos(L[1] + 4), 60 * sin(L[1] + 4)]]);
        }
}
eye_xy = [[-ipd/2, eye_y], [ipd/2, eye_y]];
module plate() {
    difference() {
        union() {
            linear_extrude(plate_t) lens_outline();
            for (p = eye_xy) translate([p[0], p[1], plate_t - eps]) cylinder(r = pad_r, h = pad_t + eps, $fn = 128);
        }
        for (p = eye_xy) translate([p[0], p[1], -1]) linear_extrude(plate_t + pad_t + 2)
            // pods are turned so the lugs end up top and bottom (connector axis horizontal)
            rotate(90) pod_hole2d();
    }
}
// The one placement of a pod on the plate (plate frame), used by the assembly view
// and by the check. s = +1 is the wearer's left eye (+x seen from the front).
// The pod's J1 (+y) turns to +x, the wearer's left, for both pods; the lugs (pod
// x axis) end up top and bottom. rotate, never mirror: a mirror would also flip
// the twist direction and the key.
module on_plate(s) {
    translate([s * ipd/2, eye_y, 0]) rotate([180, 0, 0]) translate([0, 0, -z_pin]) rotate(-90) children();
}

// Fit coupon: the cup's front end with the board counterbore and one notch, the
// diffuser counterbore (as a short ring), and a plate hole with pad.
module fit_coupon() {
    intersection() { cup(); translate([-30, -30, -cb_d - 0.1]) cube([60, 60, 4]); }
    translate([45, 0, 0]) difference() {
        cylinder(r = tube_or, h = 2.5, $fn = 128);
        translate([0, 0, -1]) cylinder(r = bore_r, h = 5, $fn = 128);
        translate([0, 0, 1.5]) cylinder(r = diff_r, h = 2, $fn = 128);
    }
    translate([0, 55, 0]) difference() {
        cylinder(r = pad_r, h = plate_t + pad_t, $fn = 128);
        translate([0, 0, -1]) linear_extrude(5) rotate(90) pod_hole2d();
    }
    translate([45, 55, 0]) diffuser();
}

// ============================================================
if (part == "cup")      translate([0, 0, cb_d]) cup();            // board end down; only the lugs (1.6 mm) overhang
if (part == "cap")      translate([0, 0, -(cap_in - cap_t)]) cap();
if (part == "diffuser") diffuser();
if (part == "plate")    plate();
if (part == "fit_coupon") translate([0, 0, cb_d + 0.1]) fit_coupon();
if (part == "assembly") {
    color("dimgray") cup();
    color("gray") cap();
    color("darkgreen") eye_board();
    color("white", 0.8) diffuser_placed();
    color("gold", 0.5) jst_plugs();
}
if (part == "plate_assembly") {
    color("dimgray") plate();
    for (s = [-1, 1]) on_plate(s) { color("slategray") cup(); color("gray") cap(); }
}
if (part == "check") {
    // seated, pod frame: printed parts against the board, plugs and each other
    intersection() {
        union() { cup(); cap(); }
        union() { eye_board(); jst_plugs(); }
    }
    intersection() { cup(); cap(); }
    intersection() { diffuser_placed(); eye_board(); }
    // cap slid on over the loaded cup (cables already plugged in); the detent
    // bumps are left off, their interference is the snap
    for (dz = [0 : 0.5 : cap_len + 2])
        intersection() {
            translate([0, 0, -dz]) cap();
            union() { cup(det = false); eye_board(); jst_plugs(); }
        }
    // plate frame, both eyes: seated pods meet the plate only on the flange and
    // lug faces; and the insertion, turned back by `twist` (self-test: also by
    // 180), must pass the lugs through the notches all the way in
    for (s = [-1, 1]) {
        intersection() { plate(); on_plate(s) union() { cup(); cap(); } }
        for (dz = [0 : 0.5 : lug_t + lug_gap + plate_t + pad_t + 0.5])
            intersection() { plate(); on_plate(s) translate([0, 0, -dz]) rotate(-twist + (insert_flip ? 180 : 0)) cup(); }
    }
}
