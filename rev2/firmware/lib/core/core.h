// Rev 2 goggle core: everything that decides what the light and sound do.
// Plain C++ with no hardware calls, so test/host_test.cpp runs it on a computer.
#pragma once
#include <cstddef>
#include <cstdint>

namespace core {

constexpr int FS = 48000;                 // audio samples per second
constexpr int BLOCK = 48;                 // samples per 1 ms step; one LED frame per step
constexpr int LEDS_PER_EYE = 7;
constexpr int LEDS = 2 * LEDS_PER_EYE;    // chain order: left eye 0-6, right eye 7-13

// ------------------------------------------------------------ settings
struct Rgb { float r, g, b; };            // linear light, 0..1

enum Wave : uint8_t { WAVE_PULSE = 0, WAVE_SINE = 1, WAVE_STEADY = 2 };
enum Noise : uint8_t { NOISE_PINK = 0, NOISE_BROWN = 1, NOISE_OCEAN = 2 };

struct Params {
    float freq;                           // flicker and beat, 0.5-40 Hz
    float duty;                           // 0.1-0.9 (pulse only)
    float soft;                           // 0 sharp .. 1 fully rounded edges (pulse only)
    float phase;                          // right eye against left, 0..1 cycle
    float jitter;                         // 0 regular .. 1 strongly irregular rhythm
    float carrier;                        // tone, 60-800 Hz
    float binaural, monaural, iso, noise; // mix levels, 0..1
    Rgb left, right;
    uint8_t wave, noiseType;
};

struct Preset {
    char name[24];
    Params p;
    float f0, f2;                         // glide f0 -> p.freq over the first fifth, -> f2 over the last
    uint16_t minutes;                     // 0 = no end
    uint16_t fadeSec;                     // fade in and out
};

void clampParams(Params &p);              // also replaces NaN and infinity
void clampPreset(Preset &p);              // also makes the name safe to print
Rgb rgbFromHex(uint32_t rrggbb);          // sRGB to linear
uint32_t hexFromRgb(const Rgb &c);
const Preset *factoryPresets(int &count);
float volumeGain(float v);                // 0..100 -> 0, then -60..0 dB

// ------------------------------------------------------------ light and sound from one phase
struct Light { Rgb eye[2]; };             // wanted light, linear 0..1, before the power cap

float pulseShape(float phase, float duty, float soft, float cyclesPerFrame);

class Engine {
public:
    Engine();
    void setTarget(const Params &p) { target_ = p; }
    void snap();                          // jump to the target (only while silent and dark)
    // One 1 ms step. fade: session envelope 0..1. out: BLOCK stereo pairs of 32-bit samples.
    void step(float fade, float volume, float bright, int32_t *out, Light &light);
    void chime();
    bool chiming() const { return chimeT_ >= 0; }
    double beats() const { return double(beat_) / 4294967296.0; }
    const Params &now() const { return cur_; }

private:
    float noiseSample(int ch);
    uint32_t rnd() { rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5; return rng_; }
    Params target_, cur_;
    uint64_t beat_ = 0;                   // cycles, 32.32 fixed point; never reset, so nothing jumps
    uint32_t carrier_ = 0;
    uint32_t cycle_ = 0;
    float rate_ = 1;                      // this cycle's speed factor (irregular rhythm)
    uint32_t rng_ = 0x1234567;
    float g_[4] = {0, 0, 0, 0};           // smoothed gains: binaural, monaural, iso, noise
    float pk_[2][3] = {}, br_[2] = {}, lp_[2] = {};
    float swell_ = 0;                     // ocean wave position, cycles
    float audio_ = 0, bell_ = 0, vol_ = 0, bri_ = 0, isoEnv_ = 0;   // ends of the last 1 ms ramps
    int chimeT_ = -1;
    uint32_t chimePh_[3] = {};
};

// ------------------------------------------------------------ last step before the LEDs
constexpr float LED_CHANNEL_A = 0.017f;   // SK9822 datasheet: 17 mA per colour at full scale
constexpr float LED_RAIL_V = 5.3f;        // worst case, for the power figure
constexpr float EYE_FULL_A = 3 * LEDS_PER_EYE * LED_CHANNEL_A;
constexpr float EYE_W_DEFAULT = 0.5f, EYE_W_MAX = 1.0f;
constexpr float PEAK_A_DEFAULT = 0.6f;
constexpr float BURST_S = 3.0f;           // seconds of the average limit that may be used at once
constexpr size_t FRAME_BYTES = 4 + 4 * LEDS + 8;

// The only way to make an LED frame. The power limits live here, so no preset, page request or
// other caller can get round them.
class LedOutput {
public:
    void setLimits(float wattsPerEye, float peakAmps);
    void encode(const Light &want, float gain, uint8_t out[FRAME_BYTES]);   // once per ms
    static void dark(uint8_t out[FRAME_BYTES]);
    float amps() const { return amps_; }          // last frame
    float watts(int eye) const { return avgOut_[eye]; }
    bool limiting() const { return limiting_; }

private:
    float eyeW_ = EYE_W_DEFAULT, peakA_ = PEAK_A_DEFAULT;
    float avgWant_[2] = {}, avgOut_[2] = {}, bucket_[2] = {0, 0};
    float amps_ = 0;
    bool limiting_ = false;
};

// ------------------------------------------------------------ supply
enum Source : uint8_t { SRC_UNKNOWN, SRC_DEFAULT, SRC_1A5, SRC_3A };
Source sourceFromCc(float cc1mV, float cc2mV);
float peakBudget(Source s, bool trustSupply, float railV);   // amps for both eyes

// ------------------------------------------------------------ LED power gate
enum GateReason : uint8_t { G_OK, G_IDLE, G_NO_GOGGLES, G_WRONG_PLUG, G_OVERVOLT, G_UNDERVOLT,
                            G_CUTOFF, G_RAIL_LOST, G_FAULT, G_STALE };
const char *reasonText(GateReason r);

struct GateIn { bool want; float plugmV, railV; bool pg, fltN, fresh; };
struct GateOut { bool en, oe, light; };   // oe: buffer enabled. light: frames may be lit

class LedGate {
public:
    GateOut step(const GateIn &in);       // once per ms
    GateReason reason() const { return why_; }

private:
    enum St : uint8_t { OFF, POWERING, DARK, ON, WAIT };
    GateOut off(GateReason r, int waitMs);
    St st_ = OFF;
    GateReason why_ = G_IDLE;
    int t_ = 0, plugT_ = 0, pgT_ = 0, wait_ = 0, faults_ = 0;
    bool over_ = false;
    int calm_ = 0;
};

// ------------------------------------------------------------ headphone un-mute order
class AudioGate {
public:
    void step(bool want);                 // once per ms, while I2S clocks run
    bool dac() const { return st_ >= 1; }
    bool amp() const { return st_ >= 2; }
    bool ready() const { return st_ == 3; }

private:
    int st_ = 0, t_ = 0;                  // 0 off, 1 DAC on, 2 amp on, 3 ready
};

// ------------------------------------------------------------ session
enum PlayState : uint8_t { P_IDLE, P_RUN, P_PAUSED, P_CHIME };

class Player {
public:
    void load(const Preset &p);           // while running: fade out, swap, fade in
    void live(const Params &p);           // slider change: applies at once, ends any glide
    void toggle();                        // start, pause, resume
    void stop();
    void kill();                          // at once, for updates
    void step(bool audioReady, Engine &e);// once per ms
    bool wantPower() const { return state_ == P_RUN || state_ == P_CHIME; }
    float fade() const { return fade_; }
    PlayState state() const { return state_; }
    uint32_t elapsedMs() const { return ms_; }
    const Preset &preset() const { return cur_; }
    const Preset &chosen() const { return haveNext_ ? next_ : cur_; }   // what a change applies to

private:
    float pathFreq() const;
    Preset cur_{}, next_{};
    bool haveNext_ = false, goPause_ = false, goStop_ = false, first_ = true;
    PlayState state_ = P_IDLE;
    float fade_ = 0;
    uint32_t ms_ = 0;
    int chimeGuard_ = 0;
};

// ------------------------------------------------------------ knob
class Encoder {                           // EC11E18244A5: 36 clicks, 18 pulses: 2 edges per click
public:
    int step(bool a, bool b);             // clicks since the last call
private:
    uint8_t last_ = 0xff;
    int acc_ = 0;
};

enum KnobEvent : uint8_t { K_NONE, K_PRESS, K_LONG };
class Button {
public:
    KnobEvent step(bool down, bool turned);
    bool held() const { return stable_; }
private:
    bool stable_ = false, used_ = false;
    int deb_ = 0, t_ = 0;
};

}  // namespace core
