// Shared between the hardware task (main.cpp) and the page and settings (web.cpp).
#pragma once
#include "core.h"

struct Settings {
    float volume;                           // 0..100
    float bright;                           // 0..100
    float eyeWatts;
    float railCal;                          // multimeter reading / own reading
    bool trustSupply;                       // the charger is stronger than it says
    core::Preset preset;                    // loaded at start
};

struct Command {
    enum Type : uint8_t { LIVE, LOAD, TOGGLE, STOP, VOLUME, BRIGHT, EYE_WATTS, TRUST, LOCK } type;
    float value;
    core::Preset preset;
};

struct Status {
    core::PlayState state;
    core::GateReason reason;
    core::Source source;
    uint32_t elapsedMs;
    float fade, freq, railV, plugmV, cc1mV, cc2mV, amps, watts[2];
    bool limiting, ledPower, ledBuffer, ampOn;
    int32_t clicks;
    Settings set;
};

// main.cpp
bool send(const Command &c);
Status status();
void setRailCal(float c);
uint32_t stimMillis();
void hangForTest();

// web.cpp
void loadSettings();
Settings settings();
core::Preset nextPreset(const core::Preset &now);   // called from the stim task: no flash, no waiting
void setupWeb();
void loopWeb();
uint32_t webBeat();                         // millis() when the web side last made progress
bool webRunning();
void logLine(const char *fmt, ...);
