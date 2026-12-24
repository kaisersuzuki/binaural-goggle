// Tests of the portable core on a computer. Run: test/run.sh
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "../lib/core/core.h"
#include "../src/latency.h"
using namespace core;

static int fails = 0, checks = 0;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)

struct Lit { float a[2]; };
// Decode a frame the way the LEDs would: amps per eye.
static Lit decode(const uint8_t *f) {
    Lit r{};
    for (int i = 0; i < 4; i++) CHECK(f[i] == 0, "start frame");
    for (size_t i = 4 + 4 * LEDS; i < FRAME_BYTES; i++) CHECK(f[i] == 0, "tail must be zeros");
    for (int i = 0; i < LEDS; i++) {
        const uint8_t *p = f + 4 + 4 * i;
        CHECK((p[0] & 0xE0) == 0xE0, "LED header");
        r.a[i / LEDS_PER_EYE] += (p[0] & 31) / 31.0f * (p[1] + p[2] + p[3]) / 255.0f * LED_CHANNEL_A;
    }
    return r;
}
static Params plain() {
    Params p{};
    p.freq = 10; p.duty = .5f; p.carrier = 200;
    p.left = p.right = {1, 1, 1};
    return p;
}

static void testFrequencyAndSync() {
    for (float f : {0.5f, 3.f, 10.f, 18.f, 40.f}) {
        Engine e; Params p = plain(); p.freq = f; p.iso = 1; e.setTarget(p); e.snap();
        int32_t b[2 * BLOCK]; Light l;
        for (int i = 0; i < 3000; i++) e.step(1, 1, 1, b, l);     // settle
        double b0 = e.beats();
        int n = 20000, rises = 0; float last = 1; double lightSum = 0;
        // Centre of light pulses against centre of tone pulses, by correlation of phase.
        double lc = 0, ls = 0, ac = 0, as = 0;
        for (int i = 0; i < n; i++) {
            double ph = 2 * M_PI * e.beats();
            e.step(1, 1, 1, b, l);
            float v = l.eye[0].r; lightSum += v;
            if (v > .5f && last <= .5f) rises++;
            last = v;
            double mid = ph + M_PI * f * .001; lc += v * cos(mid); ls += v * sin(mid);
            for (int k = 0; k < BLOCK; k++) {
                double s = double(b[2 * k]) / 2147483648.0, q = ph + 2 * M_PI * f * (k + .5) / FS;
                ac += s * s * cos(q); as += s * s * sin(q);
            }
        }
        double got = (e.beats() - b0) / (n * .001);
        CHECK(fabs(got - f) < 0.001 * f, "frequency %g, got %g", f, got);
        CHECK(abs(rises - int(f * n * .001)) <= 1, "light flashes %d at %g Hz", rises, f);
        CHECK(fabs(lightSum / n - .5) < .02, "duty at %g Hz: %g", f, lightSum / n);
        double off = (atan2(ls, lc) - atan2(as, ac)) / (2 * M_PI * f) * 1000;
        CHECK(fabs(off) < 1.0, "light and tone pulse centres %g ms apart at %g Hz", off, f);
    }
}

static void testBinaural() {
    // Left and right tones must be carrier -+ half the beat; count zero crossings over 40 s.
    Engine e; Params p = plain(); p.binaural = 1; p.freq = 10; p.carrier = 200; e.setTarget(p); e.snap();
    int32_t b[2 * BLOCK]; Light l; int up[2] = {}; int32_t last[2] = {};
    for (int i = 0; i < 1000; i++) e.step(1, 1, 1, b, l);
    for (int i = 0; i < 40000; i++) {
        e.step(1, 1, 1, b, l);
        for (int k = 0; k < BLOCK; k++) for (int c = 0; c < 2; c++) {
            if (b[2 * k + c] > 0 && last[c] <= 0) up[c]++;
            last[c] = b[2 * k + c];
        }
    }
    CHECK(abs(up[0] - 195 * 40) <= 1 && abs(up[1] - 205 * 40) <= 1, "binaural tones %g and %g Hz", up[0] / 40., up[1] / 40.);
}

static void testNoClicks() {
    // Wild slider moves must not make a jump larger than the signal itself could make.
    Engine e; srand(3);
    int32_t b[2 * BLOCK]; Light l; double last = 0, worst = 0, peak = 0, sq = 0; long n = 0;
    Params p = plain(); p.binaural = p.monaural = .5f; e.setTarget(p);
    for (int i = 0; i < 60000; i++) {
        if (i % 700 == 0) {
            p.freq = .5f + rand() % 40; p.carrier = 60 + rand() % 740; p.duty = .1f + (rand() % 80) / 100.f;
            p.binaural = (rand() % 3) / 2.f; p.monaural = (rand() % 3) / 2.f; p.iso = (rand() % 3) / 2.f;
            p.wave = uint8_t(rand() % 3); p.soft = 0; p.jitter = rand() % 2;
            e.setTarget(p);
        }
        e.step((i / 5000) % 2, (rand() % 2), 1, b, l);
        for (int k = 0; k < BLOCK; k++) {
            double s = b[2 * k] / 2147483648.0;
            worst = fmax(worst, fabs(s - last)); peak = fmax(peak, fabs(s)); last = s;
        }
    }
    double tone = 2 * M_PI * 820 / FS;                            // steepest slope of a full-scale tone
    CHECK(worst < tone * 1.15, "largest sample jump %g (a full-scale tone makes %g)", worst, tone);
    for (int type = 0; type < 3; type++) {
        Engine q; Params z = plain(); z.noise = 1; z.noiseType = uint8_t(type); q.setTarget(z); q.snap();
        double pk = 0; sq = 0; n = 0; double mean = 0;
        for (int i = 0; i < 40000; i++) {
            q.step(1, 1, 1, b, l);
            if (i > 1000) for (int k = 0; k < 2 * BLOCK; k++) { double s = b[k] / 2147483648.0; sq += s * s; mean += s; pk = fmax(pk, fabs(s)); n++; }
        }
        double rms = sqrt(sq / n);
        CHECK(rms > .08 && rms < .3 && pk < 1 && fabs(mean / n) < .01, "noise %d: rms %g peak %g mean %g", type, rms, pk, mean / n);
        printf("  noise type %d: rms %.3f, peak %.2f\n", type, rms, pk);
    }
}

static void testSilence() {
    Engine e; Params p = plain(); p.binaural = p.noise = 1; e.setTarget(p); int32_t b[2 * BLOCK]; Light l;
    for (int i = 0; i < 2000; i++) e.step(1, 1, 1, b, l);
    for (int i = 0; i < 1000; i++) e.step(0, 1, 1, b, l);
    bool zero = true; for (int32_t s : b) zero &= s == 0;
    CHECK(zero && l.eye[0].r == 0 && l.eye[1].b == 0, "fade 0 must be digital silence and dark");
    CHECK(volumeGain(0) == 0 && fabs(volumeGain(100) - 1) < 1e-6 && fabs(volumeGain(50) - .0316) < .001, "volume law");
}

static void testPhaseAndJitter() {
    Engine e; Params p = plain(); p.phase = .5f; e.setTarget(p); e.snap(); int32_t b[2 * BLOCK]; Light l;
    double both = 0; int n = 10000;
    for (int i = 0; i < 1000; i++) e.step(1, 1, 1, b, l);
    for (int i = 0; i < n; i++) { e.step(1, 1, 1, b, l); both += fmin(l.eye[0].g, l.eye[1].g); }
    CHECK(both / n < .02, "alternating eyes overlap %g", both / n);
    p.phase = 0; p.jitter = 1; e.setTarget(p); double b0 = e.beats(); int lastRise = 0, lo = 9999, hi = 0; float last = 1;
    for (int i = 0; i < 120000; i++) {
        e.step(1, 1, 1, b, l); float v = l.eye[0].g;
        if (v > .5f && last <= .5f) { if (lastRise && i > 2000) { int d = i - lastRise; if (d < lo) lo = d; if (d > hi) hi = d; } lastRise = i; }
        last = v;
    }
    double f = (e.beats() - b0) / 120;
    CHECK(fabs(f - 10) < .5 && lo < 70 && hi > 130, "irregular rhythm: mean %g Hz, periods %d-%d ms", f, lo, hi);
}

static void testPowerCap() {
    srand(7);
    uint8_t f[FRAME_BYTES]; Light w{};
    // Constant full white at every setting: the long-run average must hold.
    for (float lim : {.1f, .5f, 1.f, 50.f}) {
        LedOutput o; o.setLimits(lim, 5);
        float allowed = lim > EYE_W_MAX ? EYE_W_MAX : lim; double j[2] = {};
        w.eye[0] = w.eye[1] = {1, 1, 1};
        for (int i = 0; i < 60000; i++) { o.encode(w, 1, f); Lit a = decode(f); for (int e = 0; e < 2; e++) j[e] += a.a[e] * LED_RAIL_V * .001; }
        for (double x : j) CHECK(x <= allowed * (60 + BURST_S) * 1.001 && x > allowed * 50, "average %g W at limit %g", x / 60, allowed);
    }
    // Fuzz: random, out-of-range and NaN requests; check every 5 s window and every frame.
    LedOutput o; double joule = 0; std::vector<double> hist;
    float lim = .5f, peak = .6f; o.setLimits(lim, peak);
    for (int i = 0; i < 300000; i++) {
        if (i % 97 == 0) for (auto &e : w.eye) for (float *c : {&e.r, &e.g, &e.b}) {
            int k = rand() % 8; *c = k == 0 ? NAN : k == 1 ? INFINITY : k == 2 ? -3 : k == 3 ? 100 : (rand() % 1000) / 999.f;
        }
        o.encode(w, i % 1000 < 2 ? NAN : 1 + rand() % 3, f); Lit a = decode(f);
        if (a.a[0] + a.a[1] > peak * 1.0005f) { CHECK(false, "peak %g A", a.a[0] + a.a[1]); break; }
        joule += a.a[0] * LED_RAIL_V * .001; hist.push_back(joule);
        if (i >= 5000 && hist[i] - hist[i - 5000] > lim * (5 + BURST_S) * 1.001) { CHECK(false, "5 s window over the limit"); break; }
    }
    checks++;
    // Every factory preset at full brightness, after settling.
    int n; const Preset *ps = factoryPresets(n);
    for (int k = 0; k < n; k++) {
        Engine e; LedOutput q; q.setLimits(1, .6f); e.setTarget(ps[k].p); e.snap(); int32_t b[2 * BLOCK]; Light l; double s = 0; float top = 0;
        for (int i = 0; i < 40000; i++) { e.step(1, 0, 1, b, l); q.encode(l, 1, f); Lit a = decode(f); top = fmaxf(top, a.a[0] + a.a[1]); if (i >= 20000) s += a.a[0] * LED_RAIL_V * .001; }
        CHECK(s / 20 <= 1.02 && top <= .6003f && top > .05f, "%s: %g W, peak %g A", ps[k].name, s / 20, top);
    }
    // The average limit must dim evenly, not chop pulses short: every lit frame alike.
    { Engine e; LedOutput q; q.setLimits(.5f, .8f); Params pp = plain(); e.setTarget(pp); e.snap(); int32_t b[2 * BLOCK]; Light l; float mn = 9, mx = 0;
      for (int i = 0; i < 40000; i++) { e.step(1, 0, 1, b, l); q.encode(l, 1, f); Lit a = decode(f); if (i > 20000 && l.eye[0].r > .99f) { mn = fminf(mn, a.a[0]); mx = fmaxf(mx, a.a[0]); } }
      CHECK(mn > .9f * mx && mx > 0, "limited pulses vary: %g to %g A", mn, mx); }
    // Dim colours keep fine steps, and dark is dark.
    LedOutput d; d.setLimits(1, .6f); Light t{}; int distinct = 0, prev = -1;
    for (int i = 0; i <= 200; i++) { t.eye[0].r = (i + .5f) / 7905.f; d.encode(t, 1, f); int v = (f[4] & 31) * f[7]; if (v != prev) distinct++; prev = v; }
    CHECK(distinct > 180, "low-level steps %d of 200", distinct);
    d.encode(t, 0, f); Lit z = decode(f); CHECK(z.a[0] + z.a[1] == 0, "gain 0 must be dark");
    LedOutput::dark(f); z = decode(f); CHECK(z.a[0] + z.a[1] == 0, "dark frame");
}

static GateIn good() { return {true, 1650, 5.0f, false, true, true}; }
// Runs the gate against a simple switch model: rail good 15 ms after EN.
struct Rig {
    LedGate g; int up = 0; GateOut o{}; bool pgWorks = true;
    GateOut run(GateIn in, int ms) {
        for (int i = 0; i < ms; i++) {
            up = o.en ? up + 1 : 0;
            in.pg = pgWorks && up > 15;
            GateOut n = g.step(in);
            CHECK(!n.oe || (n.en && in.pg), "buffer on without a good rail");
            CHECK(!n.light || n.oe, "light without the buffer");
            CHECK(!n.oe || o.en, "buffer on in the same step as the switch");
            o = n;
        }
        return o;
    }
};
static void testGate() {
    Rig r; GateIn in = good(); in.want = false;
    CHECK(!r.run(in, 500).en, "off when nothing plays");
    in.want = true;
    Rig q; CHECK(!q.run(in, 95).en, "100 ms plug check"); CHECK(q.run(in, 100).light, "lights after power-up");
    in.plugmV = 3300; CHECK(!q.run(in, 1).en && q.g.reason() == G_NO_GOGGLES, "unplug");
    in.plugmV = 1650; CHECK(!q.run(in, 90).en, "replug waits"); CHECK(q.run(in, 100).light, "replug");
    in.plugmV = 20; CHECK(!q.run(in, 300).en && q.g.reason() == G_WRONG_PLUG, "Ethernet plug");
    for (int i = 0; i < 40; i++) { in.plugmV = i % 2 ? 1650 : 3300; CHECK(!q.run(in, 50).en, "chattering plug"); }
    in.plugmV = 1650; q.run(in, 300);
    in.railV = 5.31f; CHECK(!q.run(in, 1).en && q.g.reason() == G_OVERVOLT, "over-voltage");
    in.railV = 5.28f; CHECK(!q.run(in, 3000).en, "no return at 5.28 V");
    in.railV = 5.2f; CHECK(!q.run(in, 990).en, "waits 1 s"); CHECK(q.run(in, 300).light, "returns at 5.2 V");
    in.railV = NAN; CHECK(!q.run(in, 1).en, "NaN voltage");
    in.railV = 5; q.run(in, 1400); CHECK(q.o.light, "back after NaN");
    in.fresh = false; CHECK(!q.run(in, 1).en && q.g.reason() == G_STALE, "stale sensors"); in.fresh = true;
    q.run(in, 300); q.pgWorks = false; GateOut o = q.run(in, 1); CHECK(!o.en && !o.oe && q.g.reason() == G_RAIL_LOST, "rail lost");
    Rig c; c.pgWorks = false; c.run(in, 350); CHECK(!c.o.en && c.g.reason() == G_CUTOFF, "hardware cut-off is reported");
    Rig f; f.run(in, 300); in.fltN = false; for (int i = 0; i < 20000; i++) f.run(in, 1);
    CHECK(!f.o.en && f.g.reason() == G_FAULT, "faults latch"); in.fltN = true; CHECK(!f.run(in, 9000).en, "stay off after 3 faults");
    in.want = false; f.run(in, 1); in.want = true; CHECK(f.run(in, 300).light, "restart clears faults");
    Rig z; srand(11);                                             // fuzz: the rules inside run() must hold
    for (int i = 0; i < 200000; i++) {
        GateIn x = good(); int k = rand() % 60;
        x.want = k != 1; if (k == 2) x.plugmV = 0; if (k == 3) x.railV = 5.4f; if (k == 4) x.fltN = false; if (k == 5) x.fresh = false;
        z.pgWorks = k != 6;
        GateOut y = z.run(x, 1 + rand() % 3);
        if (k == 1 || k == 2 || k == 3 || k == 5) CHECK(!y.en, "bad input %d leaves power on", k);
    }
    AudioGate a; a.step(true); CHECK(!a.dac(), "DAC waits"); for (int i = 0; i < 400; i++) { a.step(true); CHECK(!a.amp() || a.dac(), "amp before DAC"); }
    CHECK(a.ready(), "audio ready"); a.step(false); CHECK(!a.ready(), "not ready at once");
    for (int i = 0; i < 100; i++) { a.step(false); CHECK(!a.amp() || a.dac(), "DAC off before amp"); } CHECK(!a.dac(), "audio off");
}

static void testPlayer() {
    int n; Preset p = factoryPresets(n)[0]; p.minutes = 5; p.fadeSec = 30;
    Engine e; Player pl; pl.load(p); int32_t b[2 * BLOCK]; Light l; float maxStep = 0, last = 0;
    auto run = [&](int ms, bool ready = true) { for (int i = 0; i < ms; i++) { pl.step(ready, e); e.step(pl.fade(), 1, 1, b, l); maxStep = fmaxf(maxStep, fabsf(pl.fade() - last)); last = pl.fade(); } };
    run(100); CHECK(!pl.wantPower() && pl.fade() == 0, "idle at boot");
    pl.toggle(); run(500, false); CHECK(pl.fade() == 0 && pl.wantPower(), "waits for audio");
    run(15000); CHECK(fabs(pl.fade() - .5) < .01, "fade in"); CHECK(fabs(e.now().freq - 11.5) < .1, "glide %g", e.now().freq);
    run(15100); CHECK(pl.fade() == 1, "full");
    pl.toggle(); run(1000); CHECK(fabs(pl.fade() - .5) < .01, "pause fades"); pl.toggle(); run(1100); CHECK(pl.fade() == 1, "press again resumes");
    pl.toggle(); run(2100); CHECK(pl.state() == P_PAUSED && !pl.wantPower(), "paused, power off");
    uint32_t t = pl.elapsedMs(); run(5000); CHECK(pl.elapsedMs() == t, "clock stops"); pl.toggle(); run(2100); CHECK(pl.fade() == 1, "resume");
    pl.load(factoryPresets(n)[3]); { Params q = pl.chosen().p; q.carrier = 333; pl.live(q); } run(1900); CHECK(!strcmp(pl.preset().name, p.name), "old preset until dark"); run(300); CHECK(!strcmp(pl.preset().name, "Alternating eyes") && pl.state() == P_RUN && pl.preset().p.carrier == 333, "preset swap keeps a change made during it");
    pl.load(p); run(2100); run(300000 - 15000); CHECK(pl.fade() < .52 && pl.fade() > .4, "fade out %g", pl.fade());
    run(15100); CHECK(pl.state() == P_CHIME || pl.state() == P_IDLE, "ends");
    run(200); bool sound = false; for (int32_t s : b) sound |= abs(s / 65536) > 20; CHECK(sound && l.eye[0].r == 0, "chime plays in the dark");
    run(5000); CHECK(pl.state() == P_IDLE && !pl.wantPower(), "idle after chime");
    pl.toggle(); run(40000); pl.stop(); run(2100); CHECK(pl.state() == P_IDLE, "stop");
    pl.toggle(); run(40000); pl.stop(); run(500); pl.load(factoryPresets(n)[3]); run(2100);
    CHECK(pl.state() == P_IDLE && !strcmp(pl.preset().name, "Alternating eyes"), "a session chosen while stopping is kept"); CHECK(maxStep < .0006f, "envelope step %g", maxStep);
    pl.toggle(); run(3000); pl.kill(); run(1); CHECK(pl.fade() == 0 && !pl.wantPower(), "kill");
}

static void testKnob() {
    Encoder e; e.step(0, 0); int n = 0; const bool A[4] = {0, 1, 1, 0}, B[4] = {0, 0, 1, 1};
    int ph = 0; auto edge = [&](int d) { ph = (ph + d + 4) % 4; n += e.step(A[ph], B[ph]); };
    for (int i = 0; i < 72; i++) edge(1);
    int turn = abs(n); CHECK(turn == 36, "one turn is 36 clicks, got %d", turn);
    for (int i = 0; i < 72; i++) edge(-1);
    CHECK(n == 0, "back to start");
    for (int i = 0; i < 50; i++) { edge(1); edge(-1); } CHECK(n == 0, "bounce");
    Button b; auto hold = [&](bool d, int ms, bool t = false) { KnobEvent r = K_NONE; for (int i = 0; i < ms; i++) { KnobEvent x = b.step(d, t && i == ms / 2); if (x) { CHECK(!r, "one event only"); r = x; } } return r; };
    CHECK(hold(true, 5) == K_NONE && hold(false, 50) == K_NONE, "glitch"); hold(true, 200); CHECK(hold(false, 50) == K_PRESS, "press");
    CHECK(hold(true, 1500) == K_LONG && hold(false, 50) == K_NONE, "long press"); CHECK(hold(true, 1500, true) == K_NONE, "hold, turn, hold is not a long press");
    hold(false, 50); hold(true, 300, true); CHECK(hold(false, 50) == K_NONE, "hold and turn is not a press");
}

static void testInputsAndSupply() {
    Preset p; memset(&p, 0xff, sizeof p); clampPreset(p);
    CHECK(p.p.freq >= .5f && p.p.freq <= 40 && p.p.carrier >= 60 && p.p.left.r >= 0 && p.p.left.r <= 1 && p.p.wave <= 2 && p.minutes <= 120, "garbage preset is made safe");
    for (const char *c = p.name; *c; c++) CHECK(strchr("<>&\"'\\", *c) == nullptr, "name characters");
    for (uint32_t h : {0u, 0xffffffu, 0xff9040u, 0x123456u}) CHECK(hexFromRgb(rgbFromHex(h)) == h, "colour %06x", unsigned(h));
    CHECK(sourceFromCc(410, 0) == SRC_DEFAULT && sourceFromCc(0, 920) == SRC_1A5 && sourceFromCc(1680, 0) == SRC_3A && sourceFromCc(0, 0) == SRC_UNKNOWN, "CC levels");
    CHECK(peakBudget(SRC_3A, false, 5.f) == .6f && peakBudget(SRC_DEFAULT, false, 5.f) == .25f && peakBudget(SRC_DEFAULT, true, 5.f) == .6f && peakBudget(SRC_3A, false, 4.5f) < .41f, "budget");
}

static void testDelay() {
    // Light for block n must leave when block n reaches the headphones.
    LightDelay d; Light in{}; int seen = -1;
    for (int i = 0; i < 100; i++) { in.eye[0].r = float(i); Light o = d.push(in); if (i >= LIGHT_DELAY_MS) seen = i - int(o.eye[0].r); }
    CHECK(seen == LIGHT_DELAY_MS, "delay %d", seen);
    CHECK(LIGHT_DELAY_MS < DMA_BLOCKS, "delay inside the buffer");
}

int main() {
    testFrequencyAndSync(); testBinaural(); testNoClicks(); testSilence(); testPhaseAndJitter();
    testPowerCap(); testGate(); testPlayer(); testKnob(); testInputsAndSupply(); testDelay();
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
