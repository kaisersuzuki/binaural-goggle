// ============================================================
// Binaural Goggle Enclosure v11 (ground-up redesign)
// ============================================================
// Board: PCB rev 1.1, geometry taken from the EasyEDA netlist
// hardware/schematic/PCB_PCB_AUDIO-CONTROLLER_2_2026-04-19.json
//   outline 82.0 x 60.0 mm, corner lobes r 4.24 around the holes
//   holes 3.2 mm, NOT symmetric (bottom pair shifted +0.51 mm in X)
//
// Frame: origin at the board outline centre, X right, Y toward
// the headphone header H4 ("top" edge of the board), Z up from
// the top of the floor.
//
// Board retention, no inserts or screws:
//   - 4 standoffs with locating pegs through the mounting holes
//   - 2 snap clips on the short edges; press the board down and
//     it clicks in, push a clip outward to release
//   - 4 hold-down tubes on the lid land on the hole lobes, so a
//     broken clip does not lose the board
//
// Connectors live on a separate slide-in PANEL PLATE in the +Y
// wall, so a wrong part size costs a 15-minute plate reprint,
// not a new box. Default plate: three standard keystone openings
// (DC barrel, 3.5 mm audio, RJ45 goggle cable) and a 5 mm LED.
//
// Parts (set `part` or use the -D flag on the command line):
//   body | lid | plate | fit_coupon | ks_coupon | assembly | check
//
// Print (QIDI Q2, PETG): 0.2 mm layers, 4 walls, 25 % gyroid,
// no supports. Body opening up, lid top face down, plate flat.
// ============================================================

part = "assembly";

$fn = 48;
eps = 0.01;

// ── Board (from the netlist) ─────────────────────────────────
pcb_t      = 1.6;
pcb_hx     = 41.0;     // half outline, X
pcb_hy     = 30.0;     // half outline, Y
lobe_r     = 4.24;
// hole centres (mm, board frame)
holes = [[-38.175,  27.080], [ 38.025,  27.080],
         [-37.667, -26.896], [ 38.533, -26.896]];
// corner-lobe arc centres (close to, not exactly on, the holes)
lobes = [[-37.995,  27.000], [ 38.000,  27.000],
         [-37.995, -27.000], [ 38.000, -27.000]];
hole_d     = 3.2;

// ── Shell ────────────────────────────────────────────────────
wall       = 2.4;
floor_t    = 2.4;
lid_t      = 2.4;
r_out      = 3.0;
standoff_h = 10.0;     // board underside height; THT leads need ~2.5
top_clear  = 24.0;     // board top to lid underside (Dupont plugs + bend)

pcb_z0 = standoff_h;              // board underside
pcb_z1 = standoff_h + pcb_t;      // board top
cav_h  = pcb_z1 + top_clear;      // lid underside

// cavity (inside of the walls)
cav_x  = 44.5;                    // half width
bay    = 40.0;                    // cable bay between board and panel
slot_w = 2.7;                     // plate slot (plate 2.2 + 0.25 each side)
cav_y0 = -32.5;
cav_y1 = pcb_hy + 1.5 + bay + slot_w;    // 74.2

// ── Standoffs and pegs ───────────────────────────────────────
standoff_d = 7.0;
peg_d      = 2.75;     // PETG shrink across the 76 mm pitch eats clearance
peg_above  = 4.0;      // v11.1: peg tip runs up inside the lid tube (was 1.3)

// ── Snap clips (short edges) ─────────────────────────────────
clip_y     = -8.0;     // centre; clear of C17/U5 (left) and H5 (right)
clip_w     = 14.0;
clip_t     = 1.8;      // v11.1: was 1.4 x 10, felt fragile on the first coupon
clip_root  = 1.2;      // arm roots this far down in a floor slot, keeps the flex soft
clip_gap   = 0.25;     // board edge to clip face
hook_in    = 1.0;      // hook reach past the clip face (engagement = hook_in - clip_gap)
hook_flat  = 0.8;      // vertical land of the hook
hook_lead  = 1.7;      // lead-in chamfer height

// ── Lid ──────────────────────────────────────────────────────
lip_t      = 1.6;
lip_h      = 4.0;
lip_gap    = 0.25;
tube_od    = 6.4;
tube_id    = 3.6;
tube_gap   = 3.0;      // tube end to board top. v11.2: 0.2 and 1.0 both held the printed lid ~2 mm open; peg (4.0) still reaches inside the tube
detent_z   = cav_h - 2.0;
detent_r   = 0.6;
detent_in  = 0.55;
detent_len = 30;

// ── Panel plate ──────────────────────────────────────────────
plate_t    = 2.2;
plate_hw   = 40.0;     // half width
win_hw     = 36.5;     // wall window half width
plate_h    = cav_h - 0.2;
rail_t     = 2.4;
sill_h     = 4.0;      // outer sill and inner rib hold the plate's bottom edge
plate_y    = cav_y1 - slot_w + 0.25;     // plate inner face

// keystone opening (face). Typical 14.5 x 16.0; tune with ks_coupon.
ks_w       = 14.9;
ks_h       = 16.3;
ks_z       = 16.0;
ks_x       = [-22, 0, 22];               // DC, audio, RJ45
led_d      = 5.1;
led_pos    = [-11, 27.5];

// ── Vents (above/beside U4 and U6, the regulators) ───────────
vent_y     = [-22, 2];
vent_x     = [-40, -28];

// ============================================================
// helpers
// ============================================================
module rrect(x0, y0, x1, y1, r) {
    translate([x0 + r, y0 + r]) offset(r = r)
        square([x1 - x0 - 2*r, y1 - y0 - 2*r]);
}

module board2d() {
    union() {
        translate([-pcb_hx, -pcb_hy]) square([2*pcb_hx, 2*pcb_hy]);
        for (l = lobes) translate(l) circle(r = lobe_r);
    }
}

module board() {
    color("darkblue") translate([0, 0, pcb_z0])
        linear_extrude(pcb_t) difference() {
            board2d();
            for (h = holes) translate(h) circle(d = hole_d);
        }
}

// Component keep-outs: pad extents from the netlist + 1 mm, with
// heights above the board top. Header heights include a mated
// Dupont housing and a wire bend.
keepouts = [
  // name,  x0,    x1,    y0,    y1,   height
  ["U1",  -27.0,  23.8, -23.0,  -3.6,  9.5],   // dsPIC in socket
  ["U2",    7.5,  19.1,   3.9,  22.6,  5.5],
  ["U15",  -4.6,   7.0,   3.5,  22.2,  5.5],
  ["U3",  -26.2,  -7.2,   0.6,  26.1,  3.5],   // module body incl. antenna
  ["H3",   34.0,  37.8,   4.0,  20.5, 23.0],
  ["H5",   30.2,  33.7, -18.6,   2.7, 23.0],
  ["H4",   11.2,  20.0,  25.3,  29.1, 23.0],
  ["H2",  -37.3, -33.5,   3.1,   9.4, 23.0],
  ["CN1", -39.0, -31.0,  12.0,  20.5, 16.0],   // JST-XH with plug
  ["H1",   24.8,  31.0, -28.4, -19.8, 10.0],   // ICSP female header
  ["U4",  -39.8, -29.7, -22.2, -14.6,  2.5],
  ["U6",  -38.5, -28.1,  -5.1,   2.6,  2.5],
  ["U5",  -38.1, -31.7, -14.6,  -5.2,  2.0],
  ["C17", -39.6, -37.8, -15.5, -12.2,  1.2],
];

// Rough keystone bodies behind the plate (punch-down RJ45 is the
// biggest common type: about 19 wide, 21 tall, 33 deep).
module ks_bodies() {
    for (x = ks_x) translate([x - 9.5, plate_y - 33, ks_z - 10.5])
        cube([19, 33, 21]);
}

module keepout_volumes() {
    for (k = keepouts)
        translate([k[1], k[3], pcb_z1])
            cube([k[2] - k[1], k[4] - k[3], k[5]]);
}

// ============================================================
// body
// ============================================================
module shell_outer() {
    translate([0, 0, -floor_t])
        linear_extrude(floor_t + cav_h)
            rrect(-cav_x - wall, cav_y0 - wall, cav_x + wall, cav_y1 + wall, r_out);
}

module cavity() {
    linear_extrude(cav_h + 1)
        rrect(-cav_x, cav_y0, cav_x, cav_y1, 1.0);
}

module standoffs() {
    for (h = holes) translate(h) {
        cylinder(d = standoff_d, h = standoff_h);
        // peg: shaft through the board, chamfered tip
        cylinder(d = peg_d, h = pcb_z1 + peg_above - 0.5);
        translate([0, 0, pcb_z1 + peg_above - 0.5])
            cylinder(d1 = peg_d, d2 = peg_d - 1.0, h = 0.5);
    }
}

// one clip on the +X edge; mirrored for -X
module clip() {
    x_in = pcb_hx + clip_gap;
    top  = pcb_z1 + 0.15 + hook_flat + hook_lead;
    translate([0, clip_y - clip_w/2, 0]) rotate([90, 0, 0]) mirror([0, 0, 1])
        linear_extrude(clip_w) polygon([
            [x_in,              -clip_root],
            [x_in + clip_t,     -clip_root],
            [x_in + clip_t,     top],
            [x_in,              top],
            [x_in - hook_in,    pcb_z1 + 0.15 + hook_flat],
            [x_in - hook_in,    pcb_z1 + 0.15],
            [x_in,              pcb_z1 + 0.15],
        ]);
}

// slot in the floor around each clip arm (both sides)
module clip_reliefs() {
    x_in = pcb_hx + clip_gap;
    for (m = [0, 1]) mirror([m, 0, 0])
        translate([x_in - 0.6, clip_y - clip_w/2 - 0.6, -clip_root])
            cube([clip_t + 1.2, clip_w + 1.2, clip_root + eps]);
}

module plate_rails() {
    for (s = [-1, 1]) mirror([s < 0 ? 1 : 0, 0, 0]) {
        // block in front of the plate end
        translate([win_hw, cav_y1 - slot_w - rail_t, 0])
            cube([cav_x - win_hw + eps, rail_t, cav_h]);
        // filler beside the plate end
        translate([plate_hw + 0.3, cav_y1 - slot_w - eps, 0])
            cube([cav_x - plate_hw - 0.3 + eps, slot_w + 2*eps, cav_h]);
    }
}

module side_vents() {
    for (y = [vent_y[0] : 4 : vent_y[1]])
        translate([-cav_x - wall - 1, y - 0.9, pcb_z1 + 3])
            cube([wall + 2, 1.8, 12]);
}

module detent_grooves() {
    for (s = [-1, 1])
        translate([s * cav_x, 10 - detent_len/2 - 2, detent_z])
            rotate([-90, 0, 0])
                cylinder(r = detent_r + 0.15, h = detent_len + 4, $fn = 16);
}

module body() {
    difference() {
        shell_outer();
        cavity();
        // panel window
        translate([-win_hw, cav_y1 - eps, sill_h])
            cube([2*win_hw, wall + 1, cav_h]);
        side_vents();
        detent_grooves();
        clip_reliefs();
    }
    standoffs();
    clip();
    mirror([1, 0, 0]) clip();      // left edge is also at -pcb_hx
    plate_rails();
    // rib behind the plate's bottom edge
    translate([-win_hw, cav_y1 - slot_w - 2.0, 0])
        cube([2*win_hw, 2.0 + eps, sill_h]);
}

// ============================================================
// lid
// ============================================================
module lid() {
    lip_x  = cav_x - lip_gap;
    lip_y0 = cav_y0 + lip_gap;
    lip_y1 = cav_y1 - slot_w - rail_t - lip_gap;   // stop short of the rails
    difference() {
        union() {
            translate([0, 0, cav_h])
                linear_extrude(lid_t)
                    rrect(-cav_x - wall, cav_y0 - wall, cav_x + wall, cav_y1 + wall, r_out);
            // locating lip
            translate([0, 0, cav_h - lip_h])
                linear_extrude(lip_h + eps) difference() {
                    rrect(-lip_x, lip_y0, lip_x, lip_y1, 0.8);
                    offset(delta = -lip_t) rrect(-lip_x, lip_y0, lip_x, lip_y1, 0.8);
                }
            // detent bumps on the long sides of the lip
            for (s = [-1, 1])
                translate([s * (lip_x - detent_r + detent_in), 10 - detent_len/2, detent_z])
                    rotate([-90, 0, 0]) cylinder(r = detent_r, h = detent_len, $fn = 16);
            // hold-down tubes
            for (h = holes) translate([h[0], h[1], pcb_z1 + tube_gap])
                cylinder(d = tube_od, h = cav_h - pcb_z1 - tube_gap + eps);
        }
        for (h = holes) translate([h[0], h[1], pcb_z1 + tube_gap - eps])
            cylinder(d = tube_id, h = cav_h - pcb_z1);
        // vent slots over the regulators
        for (y = [vent_y[0] : 4 : vent_y[1]])
            translate([vent_x[0], y - 0.9, cav_h - 1])
                cube([vent_x[1] - vent_x[0], 1.8, lid_t + 2]);
    }
}

// ============================================================
// panel plate (lies in the XZ plane in the assembly)
// ============================================================
module plate2d() {
    difference() {
        translate([-plate_hw, 0]) square([2*plate_hw, plate_h]);
        for (x = ks_x) translate([x - ks_w/2, ks_z - ks_h/2]) square([ks_w, ks_h]);
        translate(led_pos) circle(d = led_d);
    }
}

module plate_flat() { linear_extrude(plate_t) plate2d(); }

module plate_in_place() {
    translate([0, plate_y + plate_t, 0]) rotate([90, 0, 0]) plate_flat();
}

// ============================================================
// coupons
// ============================================================
// Board fit coupon: floor, standoffs, pegs and clips only.
module fit_coupon() {
    difference() {
        translate([0, 0, -floor_t]) linear_extrude(floor_t)
            rrect(-cav_x, -pcb_hy - 3, cav_x, pcb_hy + 3, 2);
        clip_reliefs();
        // save filament: open the middle of the floor
        translate([0, 0, -floor_t - 1]) linear_extrude(floor_t + 2)
            rrect(-30, -18, 30, 18, 4);
    }
    standoffs();
    clip();
    mirror([1, 0, 0]) clip();
}

// Keystone fit coupon: three openings, -0.4 / nominal / +0.4.
module ks_coupon() {
    difference() {
        translate([-30, -12, 0]) cube([60, 24, plate_t]);
        for (i = [-1 : 1]) translate([i * 20, 0, -1])
            linear_extrude(plate_t + 2)
                square([ks_w + 0.4*i, ks_h + 0.4*i], center = true);
        // notch marks the small end (-0.4)
        translate([-30 - eps, -1, -1]) cube([1.5, 2, plate_t + 2]);
    }
}

// ============================================================
// output
// ============================================================
if (part == "body")       body();
if (part == "lid")        translate([0, 0, cav_h + lid_t]) rotate([180, 0, 0]) lid();   // flipped, not mirrored
if (part == "plate")      plate_flat();
if (part == "fit_coupon") translate([0, 0, floor_t]) fit_coupon();
if (part == "ks_coupon")  ks_coupon();
if (part == "assembly") {
    color("gray", 0.9) body();
    board();
    color("orange", 0.35) keepout_volumes();
    color("lightgray", 0.5) lid();
    color("tan") plate_in_place();
}
// Clearance check: renders the overlap between the enclosure and the
// component keep-outs. An empty result means no collision.
if (part == "check") {
    intersection() {
        keepout_volumes();
        union() { body(); lid(); plate_in_place(); ks_bodies(); }
    }
    intersection() {
        ks_bodies();
        union() { body(); lid(); board(); }
    }
}
