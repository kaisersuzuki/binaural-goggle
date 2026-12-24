// How long light waits so that it leaves together with its sound.
#pragma once
#include "core.h"

// I2S buffer: DMA_BLOCKS blocks of 1 ms. When a write returns, the block just written has the
// other DMA_BLOCKS - 1 ahead of it. Calculated, not yet measured: check with the phone
// slow-motion test (spec 6) and correct it here.
constexpr int DMA_BLOCKS = 8;
constexpr int LIGHT_DELAY_MS = DMA_BLOCKS - 1;

class LightDelay {
public:
    core::Light push(const core::Light &in) {
        core::Light out = ring_[i_];
        ring_[i_] = in;
        i_ = (i_ + 1) % LIGHT_DELAY_MS;
        return out;
    }
private:
    core::Light ring_[LIGHT_DELAY_MS] = {};
    int i_ = 0;
};
