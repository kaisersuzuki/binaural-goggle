#include "core.h"

#include <cmath>
#include <cstring>
#include <initializer_list>

namespace core {

namespace {
constexpr float DT = float(BLOCK) / FS;   // 1 ms
constexpr float TWO32 = 4294967296.0f;

float clampf(float x, float lo, float hi) {
    if (!(x == x)) return lo;             // NaN
    return x < lo ? lo : x > hi ? hi : x;
}
float smoothstep(float x) { x = clampf(x, 0, 1); return x * x * (3 - 2 * x); }
float slew(float from, float to, float tau) { return from + (to - from) * (DT / tau); }

struct SineTable {
    float v[1025];
    SineTable() { for (int i = 0; i <= 1024; i++) v[i] = float(std::sin(2 * M_PI * i / 1024)); }
};
const SineTable SINE;

inline float sine(uint32_t phase) {       // phase: 2^32 = one cycle
    uint32_t i = phase >> 22;
    float f = float(phase & 0x3fffff) * (1.0f / 4194304.0f);
    return SINE.v[i] + (SINE.v[i + 1] - SINE.v[i]) * f;
}
float limit(float x) {                    // straight to 0.8, then rounds off below 1
    float a = std::fabs(x);
    if (a <= 0.8f) return x;
    float t = (a - 0.8f) * 5;
    a = 0.8f + 0.199f * t / (1 + t);
    return x < 0 ? -a : a;
}
}  // namespace

// ------------------------------------------------------------ settings
void clampParams(Params &p) {
    p.freq = clampf(p.freq, 0.5f, 40);
    p.duty = clampf(p.duty, 0.1f, 0.9f);
    p.soft = clampf(p.soft, 0, 1);
    p.phase = clampf(p.phase, 0, 1);
    p.jitter = clampf(p.jitter, 0, 1);
    p.carrier = clampf(p.carrier, 60, 800);
    for (float *g : {&p.binaural, &p.monaural, &p.iso, &p.noise, &p.left.r, &p.left.g, &p.left.b,
                     &p.right.r, &p.right.g, &p.right.b})
        *g = clampf(*g, 0, 1);
    if (p.wave > WAVE_STEADY) p.wave = WAVE_PULSE;
    if (p.noiseType > NOISE_OCEAN) p.noiseType = NOISE_PINK;
}

void clampPreset(Preset &p) {
    clampParams(p.p);
    p.f0 = clampf(p.f0, 0.5f, 40);
    p.f2 = clampf(p.f2, 0.5f, 40);
    if (p.minutes > 120) p.minutes = 120;
    p.fadeSec = uint16_t(clampf(p.fadeSec, 5, 120));
    if (p.minutes && p.fadeSec > p.minutes * 20) p.fadeSec = uint16_t(p.minutes * 20);
    p.name[sizeof p.name - 1] = 0;
    for (char *c = p.name; *c; c++) {
        bool ok = (*c >= 'a' && *c <= 'z') || (*c >= 'A' && *c <= 'Z') || (*c >= '0' && *c <= '9') ||
                  *c == ' ' || *c == '-';
        if (!ok) *c = ' ';
    }
    if (!p.name[0]) std::strcpy(p.name, "Untitled");
}

Rgb rgbFromHex(uint32_t h) {
    auto lin = [](uint32_t v) { return std::pow(float(v & 255) / 255.0f, 2.2f); };
    return {lin(h >> 16), lin(h >> 8), lin(h)};
}
uint32_t hexFromRgb(const Rgb &c) {
    auto enc = [](float v) { return uint32_t(std::lround(255 * std::pow(clampf(v, 0, 1), 1 / 2.2f))); };
    return enc(c.r) << 16 | enc(c.g) << 8 | enc(c.b);
}
float volumeGain(float v) {
    v = clampf(v, 0, 100);
    return v <= 0 ? 0 : std::pow(10.0f, (v - 100) * 0.03f);
}

const Preset *factoryPresets(int &count) {
    static Preset list[8];
    static bool made = false;
    if (!made) {
        auto mk = [](const char *n, float f0, float f1, float f2, uint8_t wave, float duty, float soft,
                     float phase, float jitter, float carrier, float bin, float mono, float iso,
                     float noise, uint8_t nt, uint32_t l, uint32_t r, int min) {
            Preset p{};
            std::strncpy(p.name, n, sizeof p.name - 1);
            p.p = {f1, duty, soft, phase, jitter, carrier, bin, mono, iso, noise,
                   rgbFromHex(l), rgbFromHex(r), wave, nt};
            p.f0 = f0; p.f2 = f2; p.minutes = uint16_t(min); p.fadeSec = 45;
            clampPreset(p);
            return p;
        };
        const uint8_t PU = WAVE_PULSE, SI = WAVE_SINE, ST = WAVE_STEADY;
        list[0] = mk("Alpha geometry", 12, 10, 8, PU, .5f, .1f, 0, 0, 200, .5f, .3f, 0, .3f, NOISE_PINK, 0xffffff, 0xffffff, 20);
        list[1] = mk("Slow descent", 10, 6, 4, PU, .5f, .5f, 0, 0, 160, .5f, .3f, 0, .5f, NOISE_BROWN, 0xff9040, 0xff9040, 25);
        list[2] = mk("Theta drift", 8, 5, 4.5f, SI, .5f, 0, 0, 0, 140, .5f, .3f, 0, .6f, NOISE_OCEAN, 0x9060ff, 0x9060ff, 30);
        list[3] = mk("Alternating eyes", 10, 9, 8, PU, .5f, .2f, .5f, 0, 180, .5f, .3f, 0, .3f, NOISE_PINK, 0xff4030, 0x4060ff, 15);
        list[4] = mk("Bright focus", 12, 16, 14, PU, .4f, .1f, 0, 0, 220, .3f, .2f, .4f, .2f, NOISE_PINK, 0xffffff, 0xffffff, 15);
        list[5] = mk("Free rhythm", 10, 10, 8, PU, .5f, .1f, 0, .7f, 200, 0, .3f, .4f, .3f, NOISE_PINK, 0xffc080, 0xffc080, 15);
        list[6] = mk("Ganzfeld red", 6, 6, 6, ST, .5f, 0, 0, 0, 120, 0, 0, 0, .8f, NOISE_BROWN, 0xff3010, 0xff3010, 20);
        list[7] = mk("Ocean rest", 6, 4, 3, SI, .5f, 0, 0, 0, 110, .3f, .2f, 0, .9f, NOISE_OCEAN, 0x3060ff, 0x3060ff, 30);
        made = true;
    }
    count = 8;
    return list;
}

// ------------------------------------------------------------ light and sound
// Brightness 0..1 at a phase in cycles. The pulse is centred on phase 0, where the monaural beat
// is loudest. Edges are never shorter than one LED frame, so the average stays equal to the duty.
float pulseShape(float phase, float duty, float soft, float cyclesPerFrame) {
    float a = std::fabs(phase - std::floor(phase + 0.5f));      // distance from the centre, 0..0.5
    float room = duty < 0.5f ? duty : 1 - duty;
    float e = soft * room;
    if (e < cyclesPerFrame) e = cyclesPerFrame;
    return smoothstep((duty * 0.5f + e * 0.5f - a) / e);
}

Engine::Engine() {
    int n;
    target_ = cur_ = factoryPresets(n)[0].p;
}
void Engine::snap() { cur_ = target_; }

float Engine::noiseSample(int ch) {
    float w = float(int32_t(rnd())) * (1.0f / 2147483648.0f);
    if (cur_.noiseType == NOISE_PINK) {   // P. Kellet's three-pole pink filter
        float *b = pk_[ch];
        b[0] = 0.99765f * b[0] + w * 0.0990460f;
        b[1] = 0.96300f * b[1] + w * 0.2965164f;
        b[2] = 0.57000f * b[2] + w * 1.0526913f;
        return (b[0] + b[1] + b[2] + w * 0.1848f) * 0.12f;
    }
    br_[ch] = 0.997f * br_[ch] + w * 0.02f;
    if (cur_.noiseType == NOISE_BROWN) return br_[ch] * 1.2f;
    lp_[ch] += (w - lp_[ch]) * 0.06f;     // ocean: surf over a low rumble
    float s = sine(uint32_t(swell_ * TWO32) + (ch ? 0x18000000u : 0)) * 0.5f + 0.5f;
    return br_[ch] * 0.6f + lp_[ch] * 1.1f * s * s;
}

void Engine::chime() { chimeT_ = 0; for (auto &p : chimePh_) p = 0; }

void Engine::step(float fade, float volume, float bright, int32_t *out, Light &light) {
    const Params &t = target_;
    cur_.wave = t.wave; cur_.noiseType = t.noiseType;
    cur_.freq = slew(cur_.freq, t.freq, 0.3f);
    cur_.carrier = slew(cur_.carrier, t.carrier, 0.2f);
    cur_.duty = slew(cur_.duty, t.duty, 0.1f);
    cur_.soft = slew(cur_.soft, t.soft, 0.1f);
    cur_.phase = slew(cur_.phase, t.phase, 0.3f);
    cur_.jitter = t.jitter;
    for (auto m : {&Params::left, &Params::right}) {
        (cur_.*m).r = slew((cur_.*m).r, (t.*m).r, 0.15f);
        (cur_.*m).g = slew((cur_.*m).g, (t.*m).g, 0.15f);
        (cur_.*m).b = slew((cur_.*m).b, (t.*m).b, 0.15f);
    }
    fade = clampf(fade, 0, 1);
    vol_ = slew(vol_, clampf(volume, 0, 1), 0.03f);
    bri_ = slew(bri_, clampf(bright, 0, 1), 0.05f);

    // Light: taken at the middle of this millisecond.
    float perFrame = cur_.freq * rate_ * DT;
    float ph = float(uint32_t(beat_)) / TWO32 + perFrame * 0.5f;
    float level = std::pow(bri_ * fade, 2.2f);
    for (int e = 0; e < 2; e++) {
        float q = ph - (e ? cur_.phase : 0);
        float s = cur_.wave == WAVE_STEADY ? 1
                : cur_.wave == WAVE_SINE ? 0.5f + 0.5f * std::cos(2 * float(M_PI) * q)
                : pulseShape(q, cur_.duty, cur_.soft, perFrame);
        const Rgb &c = e ? cur_.right : cur_.left;
        light.eye[e] = {c.r * s * level, c.g * s * level, c.b * s * level};
    }

    // Sound: every gain moves in a straight line across the block.
    float want[4] = {t.binaural, t.monaural, t.iso, t.noise}, g0[4], dg[4], sum = 0;
    for (float w : want) sum += w;
    float norm = sum > 1 ? 1 / sum : 1;
    for (int i = 0; i < 4; i++) {
        g0[i] = g_[i];
        g_[i] = slew(g_[i], want[i] * norm, 0.05f);
        dg[i] = (g_[i] - g0[i]) / BLOCK;
    }
    float a0 = audio_; audio_ = 0.9f * vol_ * fade * fade;
    float b0 = bell_;  bell_ = 0.3f * vol_;
    float da = (audio_ - a0) / BLOCK, db = (bell_ - b0) / BLOCK;
    // Tone pulses have edges of at least 8 ms, so they never click.
    float endPh = float(uint32_t(beat_)) / TWO32 + perFrame;
    float i0 = isoEnv_;
    isoEnv_ = pulseShape(endPh, cur_.duty, cur_.soft, 8 * perFrame);
    float di = (isoEnv_ - i0) / BLOCK;
    swell_ += DT / 9;                     // one ocean wave every 9 s
    if (swell_ >= 1) swell_ -= 1;

    uint32_t dc = uint32_t(cur_.carrier / FS * TWO32);
    uint32_t dbeat = uint32_t(cur_.freq * rate_ / FS * TWO32);
    for (int n = 0; n < BLOCK; n++) {
        float ga = a0 + da * n, m[2];
        uint32_t half = uint32_t(beat_ >> 1);
        float sl = sine(carrier_ - half), sr = sine(carrier_ + half), sc = sine(carrier_);
        float common = (g0[1] + dg[1] * n) * 0.5f * (sl + sr) +
                       (g0[2] + dg[2] * n) * (i0 + di * n) * sc;
        float bin = g0[0] + dg[0] * n, noi = g0[3] + dg[3] * n;
        m[0] = (common + bin * sl + noi * noiseSample(0)) * ga;
        m[1] = (common + bin * sr + noi * noiseSample(1)) * ga;
        if (chimeT_ >= 0) {
            static const float F[3] = {528, 1056, 1590}, A[3] = {.6f, .25f, .15f}, D[3] = {1.1f, .6f, .35f};
            float s = chimeT_ / float(FS), c = 0;
            for (int k = 0; k < 3; k++) {
                c += A[k] * std::exp(-s / D[k]) * sine(chimePh_[k]);
                chimePh_[k] += uint32_t(F[k] / FS * TWO32);
            }
            c *= smoothstep(s / 0.02f) * smoothstep((4 - s) / 0.5f) * (b0 + db * n);
            m[0] += c; m[1] += c;
            if (++chimeT_ >= 4 * FS) chimeT_ = -1;
        }
        out[2 * n] = int32_t(limit(m[0]) * 2147483000.0f);
        out[2 * n + 1] = int32_t(limit(m[1]) * 2147483000.0f);
        carrier_ += dc;
        beat_ += dbeat;
        if (uint32_t(beat_ >> 32) != cycle_) {
            cycle_ = uint32_t(beat_ >> 32);
            // Irregular rhythm: a random period per cycle, with the right average.
            float u = float(int32_t(rnd())) * (1.0f / 2147483648.0f);
            rate_ = 1 / (1 + 0.6f * cur_.jitter * u);
            dbeat = uint32_t(cur_.freq * rate_ / FS * TWO32);
        }
    }
}

// ------------------------------------------------------------ last step before the LEDs
void LedOutput::setLimits(float w, float a) {
    eyeW_ = clampf(w, 0, EYE_W_MAX);
    peakA_ = clampf(a, 0, 2 * EYE_FULL_A);
}

// SK9822 frame: 32 zero bits, 14 x [111 + 5-bit current, blue, green, red], then zeros. The
// datasheet ends with 32 one bits, which a slipped chain would show as full white; zeros carry
// the same clocks and can never be taken for LED data.
void LedOutput::dark(uint8_t out[FRAME_BYTES]) {
    std::memset(out, 0, FRAME_BYTES);
    for (int i = 0; i < LEDS; i++) out[4 + 4 * i] = 0xE0;
}

void LedOutput::encode(const Light &want, float gain, uint8_t out[FRAME_BYTES]) {
    gain = clampf(gain, 0, 1);
    float c[2][3], amps[2];
    limiting_ = false;
    for (int e = 0; e < 2; e++) {
        const Rgb &w = want.eye[e];
        c[e][0] = clampf(w.b, 0, 1) * gain;
        c[e][1] = clampf(w.g, 0, 1) * gain;
        c[e][2] = clampf(w.r, 0, 1) * gain;
        float full = (c[e][0] + c[e][1] + c[e][2]) * LEDS_PER_EYE * LED_CHANNEL_A;
        float watts = full * LED_RAIL_V;
        // Smooth control on the average, then a hard energy budget behind it.
        avgWant_[e] = slew(avgWant_[e], watts, 3);
        float k = avgWant_[e] > eyeW_ ? eyeW_ / avgWant_[e] : 1;
        bucket_[e] += eyeW_ * DT;
        if (bucket_[e] > eyeW_ * BURST_S) bucket_[e] = eyeW_ * BURST_S;
        float need = watts * k * DT;
        if (need > bucket_[e]) k *= bucket_[e] / need;
        if (k < 1) limiting_ = true;
        for (float &x : c[e]) x *= k;
        amps[e] = full * k;
    }
    float total = amps[0] + amps[1];
    if (total > peakA_) {
        float k = peakA_ / total;
        for (auto &eye : c) for (float &x : eye) x *= k;
        amps[0] *= k; amps[1] *= k; total = peakA_;
        limiting_ = true;
    }
    amps_ = total;
    dark(out);
    for (int e = 0; e < 2; e++) {
        float used = amps[e] * LED_RAIL_V;
        bucket_[e] -= used * DT;
        if (bucket_[e] < 0) bucket_[e] = 0;
        avgOut_[e] = slew(avgOut_[e], used, 3);
        float top = c[e][0] > c[e][1] ? c[e][0] : c[e][1];
        if (c[e][2] > top) top = c[e][2];
        int cur = int(std::ceil(top * 31));   // lowest current step that fits: finest colour steps
        if (cur < 1) continue;
        if (cur > 31) cur = 31;
        uint8_t q[3];
        for (int i = 0; i < 3; i++) {         // rounded down: never above the limited value
            float v = c[e][i] * 31 * 255 / cur;
            q[i] = uint8_t(v > 255 ? 255 : v);
        }
        for (int i = 0; i < LEDS_PER_EYE; i++) {
            uint8_t *p = out + 4 + 4 * (e * LEDS_PER_EYE + i);
            p[0] = uint8_t(0xE0 | cur);
            p[1] = q[0]; p[2] = q[1]; p[3] = q[2];
        }
    }
}

// ------------------------------------------------------------ supply
Source sourceFromCc(float a, float b) {   // USB Type-C sink thresholds for a 5.1k pull-down
    float v = a > b ? a : b;
    if (!(v > 200)) return SRC_UNKNOWN;
    return v < 660 ? SRC_DEFAULT : v < 1230 ? SRC_1A5 : SRC_3A;
}

float peakBudget(Source s, bool trust, float railV) {
    float a = (trust || s == SRC_1A5 || s == SRC_3A) ? PEAK_A_DEFAULT : 0.25f;
    // Keep the far eye at 4.3 V or more: about 0.5 ohm of cable, switch and connectors (spec 4.4).
    float far = (railV - 4.3f) / 0.5f;
    if (far < 0.1f) far = 0.1f;
    return far < a ? far : a;
}

// ------------------------------------------------------------ LED power gate
const char *reasonText(GateReason r) {
    switch (r) {
        case G_OK: return "on";
        case G_IDLE: return "off";
        case G_NO_GOGGLES: return "goggles not plugged in";
        case G_WRONG_PLUG: return "wrong device in the goggle socket";
        case G_OVERVOLT: return "charger voltage too high, light off";
        case G_UNDERVOLT: return "charger voltage too low, light off";
        case G_CUTOFF: return "light power did not start; try another charger";
        case G_RAIL_LOST: return "light power was cut";
        case G_FAULT: return "light overload; check the cable and restart the session";
        case G_STALE: return "sensor readings stopped";
    }
    return "?";
}

GateOut LedGate::off(GateReason r, int waitMs) {
    st_ = waitMs ? WAIT : OFF;
    wait_ = waitMs;
    t_ = pgT_ = 0;
    why_ = r;
    return {false, false, false};
}

GateOut LedGate::step(const GateIn &in) {
    // Over-voltage: off above 5.30 V, back only after a full second below 5.25 V.
    if (!(in.railV <= 5.30f)) { over_ = true; calm_ = 0; }
    else if (over_ && in.railV < 5.25f && ++calm_ >= 1000) over_ = false;
    else if (over_ && in.railV >= 5.25f) calm_ = 0;
    bool plug = in.plugmV >= 1300 && in.plugmV <= 2000;
    plugT_ = plug ? plugT_ + (plugT_ < 100) : 0;

    if (!in.want) { faults_ = 0; return off(G_IDLE, 0); }
    if (!in.fresh) return off(G_STALE, 0);
    if (!plug) return off(in.plugmV > 2000 ? G_NO_GOGGLES : G_WRONG_PLUG, 0);
    if (over_) return off(G_OVERVOLT, 0);
    if (!(in.railV >= 4.0f)) return off(G_UNDERVOLT, 0);
    if (faults_ >= 3) return off(G_FAULT, 0);      // until the session is stopped or paused

    switch (st_) {
        case WAIT:
            if (--wait_ > 0) return {false, false, false};
            st_ = OFF;
            [[fallthrough]];
        case OFF:
            if (plugT_ < 100) return {false, false, false};
            st_ = POWERING;
            t_ = pgT_ = 0;
            [[fallthrough]];
        case POWERING:
            pgT_ = in.pg ? pgT_ + 1 : 0;
            if (pgT_ >= 5) { st_ = DARK; t_ = 0; return {true, true, false}; }
            if (++t_ > 200) return off(G_CUTOFF, 5000);
            return {true, false, false};
        case DARK:
        case ON:
            if (!in.pg) return off(G_RAIL_LOST, 1000);
            if (!in.fltN) { faults_++; return off(G_FAULT, 2000); }
            if (st_ == DARK && ++t_ >= 20) st_ = ON;
            why_ = G_OK;
            return {true, true, st_ == ON};
    }
    return off(G_IDLE, 0);
}

// ------------------------------------------------------------ headphones
void AudioGate::step(bool want) {
    static const int UP[4] = {100, 50, 150, 0};   // zeros flowing, DAC settled, amp settled
    if (want) {
        if (st_ < 3 && ++t_ >= UP[st_]) { st_++; t_ = 0; }
    } else if (st_ > 0) {
        if (st_ > 2) { st_ = 2; t_ = 0; }
        if (++t_ >= 20) { st_--; t_ = 0; }
    } else {
        t_ = 0;
    }
}

// ------------------------------------------------------------ session
void Player::load(const Preset &p) {
    if (state_ == P_RUN && fade_ > 0) { next_ = p; haveNext_ = true; return; }
    cur_ = p; ms_ = 0; first_ = true; haveNext_ = false;
    if (state_ == P_PAUSED) state_ = P_IDLE;
}
void Player::live(const Params &p) {
    Preset &d = haveNext_ ? next_ : cur_;
    if (std::fabs(p.freq - d.p.freq) > 0.001f) d.f0 = d.f2 = p.freq;
    d.p = p;
}
void Player::toggle() {
    switch (state_) {
        case P_IDLE: ms_ = 0; first_ = true; fade_ = 0; goPause_ = goStop_ = false; state_ = P_RUN; break;
        case P_RUN: goPause_ = !(goPause_ || goStop_); goStop_ = false; break;
        case P_PAUSED: state_ = P_RUN; goPause_ = goStop_ = false; break;
        case P_CHIME: break;
    }
}
void Player::stop() {
    if (state_ == P_RUN) goStop_ = true;
    else if (state_ == P_PAUSED) { state_ = P_IDLE; ms_ = 0; }
}
void Player::kill() {
    state_ = P_IDLE; fade_ = 0; ms_ = 0;
    goPause_ = goStop_ = haveNext_ = false;
}

float Player::pathFreq() const {
    float f1 = cur_.p.freq, t = ms_ * 0.001f;
    float T = cur_.minutes ? cur_.minutes * 60.0f : 900;
    if (t < 0.2f * T) return cur_.f0 + (f1 - cur_.f0) * t / (0.2f * T);
    if (!cur_.minutes || t < 0.8f * T) return f1;
    return f1 + (cur_.f2 - f1) * clampf((t - 0.8f * T) / (0.2f * T), 0, 1);
}

void Player::step(bool audioReady, Engine &e) {
    Params p = cur_.p;
    p.freq = pathFreq();
    e.setTarget(p);
    if (state_ == P_CHIME) {
        if (chimeGuard_ == 0 && audioReady) { e.chime(); chimeGuard_ = 1; }
        else if (chimeGuard_ && !e.chiming()) { state_ = P_IDLE; ms_ = 0; }
        return;
    }
    if (state_ != P_RUN) { fade_ = 0; return; }
    if (fade_ <= 0 && !goPause_ && !goStop_) e.snap();       // silent and dark: no glide needed
    float end = 1;
    if (cur_.minutes) {
        float left = cur_.minutes * 60.0f - ms_ * 0.001f;
        end = clampf(left / cur_.fadeSec, 0, 1);
    }
    bool down = goPause_ || goStop_ || haveNext_;
    if (down) {
        fade_ -= DT / 2;                                     // 2 s
        if (fade_ > 0) return;
        fade_ = 0;
        if (goStop_) {
            if (haveNext_) cur_ = next_;                     // chosen while it was stopping
            kill();
            return;
        }
        if (haveNext_) { cur_ = next_; haveNext_ = false; ms_ = 0; first_ = true; }
        if (goPause_) { goPause_ = false; state_ = P_PAUSED; }
        return;
    }
    if (!audioReady) return;
    ms_++;
    fade_ += first_ ? DT / cur_.fadeSec : DT / 2;
    if (fade_ >= 1) { fade_ = 1; first_ = false; }
    if (fade_ > end) fade_ = end;
    if (end <= 0) { fade_ = 0; state_ = P_CHIME; chimeGuard_ = 0; }
}

// ------------------------------------------------------------ knob
int Encoder::step(bool a, bool b) {
    static const int8_t MOVE[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
    uint8_t now = uint8_t(a << 1 | b);
    if (last_ == 0xff) last_ = now;
    acc_ += MOVE[last_ << 2 | now];
    last_ = now;
    // Two edges per click. Bounce adds +1 and -1, which cancel; where the knob rests in the
    // cycle does not matter.
    int n = acc_ / 2;
    acc_ -= n * 2;
    return n;
}

KnobEvent Button::step(bool down, bool turned) {
    KnobEvent ev = K_NONE;
    deb_ = down != stable_ ? deb_ + 1 : 0;
    if (stable_ && turned) used_ = true;                     // hold and turn: not a press
    if (deb_ >= 15) {
        deb_ = 0;
        stable_ = down;
        if (down) { t_ = 0; used_ = false; }
        else if (!used_) ev = K_PRESS;
    }
    if (stable_ && !used_ && ++t_ >= 800) { used_ = true; ev = K_LONG; }
    return ev;
}

}  // namespace core
