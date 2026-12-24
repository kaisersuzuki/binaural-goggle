// Rev 2 goggle control box: hardware layer.
//
// Tasks:
//   stim   core 1, top priority. Every millisecond: 48 audio samples, one LED frame, the power
//          and mute sequences, the knob. It alone feeds the hardware watchdog.
//   sense  core 0. Reads the slow analog inputs. stim cuts the light if it stops.
//   loop   core 1, low priority. Web page, WiFi, settings, USB log.
// No flash writes while a session runs: they stall both cores and would break up light and sound.
#include <Arduino.h>
#include <Preferences.h>
#include <driver/i2s.h>
#include <driver/spi_master.h>
#include <esp_ota_ops.h>
#include <hal/wdt_hal.h>
#include <soc/rtc.h>
#include <soc/rtc_cntl_struct.h>

#include "app.h"
#include "latency.h"
#include "pins.h"

using namespace core;

static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
static QueueHandle_t commands;
static Status shared{};                     // written by stim, read by the page
static volatile float railV = 0, plugmV = 0, cc1mV = 0, cc2mV = 0, railCal = 1;
static volatile uint32_t senseBeat = 0, stimBeat = 0;
static volatile bool testHang = false;

bool send(const Command &c) { return xQueueSend(commands, &c, pdMS_TO_TICKS(50)) == pdTRUE; }
Status status() {
    portENTER_CRITICAL(&mux);
    Status s = shared;
    portEXIT_CRITICAL(&mux);
    return s;
}
void setRailCal(float c) { railCal = c; }
uint32_t stimMillis() { return stimBeat; }

// ------------------------------------------------------------ outputs
static void safePins() {                    // same levels as the board's pull resistors
    const int low[] = {PIN_LED_EN, PIN_AMP_EN, PIN_DAC_XSMT, PIN_STATUS_LED};
    digitalWrite(PIN_LED_OE_N, HIGH);
    pinMode(PIN_LED_OE_N, OUTPUT);
    digitalWrite(PIN_LED_OE_N, HIGH);
    for (int p : low) { digitalWrite(p, LOW); pinMode(p, OUTPUT); digitalWrite(p, LOW); }
}

static spi_device_handle_t leds;
static uint8_t *ledBuf;                     // DMA memory
static void setupLeds() {
    // Only clock and data. Arduino's default SPI.begin() would also take GPIO13, the LED power switch.
    spi_bus_config_t bus = {};
    bus.sclk_io_num = PIN_LED_CLK_3V3;
    bus.mosi_io_num = PIN_LED_DAT_3V3;
    bus.miso_io_num = bus.quadwp_io_num = bus.quadhd_io_num = -1;
    bus.max_transfer_sz = FRAME_BYTES;
    spi_device_interface_config_t dev = {};
    dev.clock_speed_hz = 2000000;
    dev.mode = 0;
    dev.spics_io_num = -1;
    dev.queue_size = 1;
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO));
    ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST, &dev, &leds));
    ledBuf = static_cast<uint8_t *>(heap_caps_calloc(1, (FRAME_BYTES + 3) & ~3u, MALLOC_CAP_DMA));
    ESP_ERROR_CHECK(ledBuf ? ESP_OK : ESP_ERR_NO_MEM);
}
static void sendLeds() {                    // 0.27 ms
    spi_transaction_t t = {};
    t.length = FRAME_BYTES * 8;
    t.tx_buffer = ledBuf;
    spi_device_polling_transmit(leds, &t);
}

static void setupAudio() {
    i2s_config_t c = {};
    c.mode = i2s_mode_t(I2S_MODE_MASTER | I2S_MODE_TX);
    c.sample_rate = FS;
    c.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;      // bit clock 64 x FS, which the DAC's PLL needs
    c.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
    c.communication_format = I2S_COMM_FORMAT_STAND_I2S; // DAC FMT pin is grounded
    c.dma_buf_count = DMA_BLOCKS;
    c.dma_buf_len = BLOCK;
    c.tx_desc_auto_clear = true;                        // silence, not a stutter, if stim is late
    ESP_ERROR_CHECK(i2s_driver_install(I2S_NUM_0, &c, 0, nullptr));
    i2s_pin_config_t p = {};
    p.mck_io_num = I2S_PIN_NO_CHANGE;                   // 0 would drive a clock onto GPIO0 (BOOT)
    p.bck_io_num = PIN_I2S_BCK;
    p.ws_io_num = PIN_I2S_LRCK;
    p.data_out_num = PIN_I2S_DOUT;
    p.data_in_num = I2S_PIN_NO_CHANGE;
    ESP_ERROR_CHECK(i2s_set_pin(I2S_NUM_0, &p));
    i2s_zero_dma_buffer(I2S_NUM_0);
}

// ------------------------------------------------------------ RTC watchdog (spec 4.7)
static wdt_hal_context_t rwdt;
static void watchdog(uint32_t ms) {
    wdt_hal_init(&rwdt, WDT_RWDT, 0, false);
    rwdt.inst = WDT_RWDT;
    rwdt.rwdt_dev = &RTCCNTL;
    wdt_hal_write_protect_disable(&rwdt);
    wdt_hal_config_stage(&rwdt, WDT_STAGE0, uint32_t(uint64_t(rtc_clk_slow_freq_get_hz()) * ms / 1000),
                         WDT_STAGE_ACTION_RESET_RTC);
    wdt_hal_enable(&rwdt);
    wdt_hal_write_protect_enable(&rwdt);
}
static void feed() {
    wdt_hal_write_protect_disable(&rwdt);
    wdt_hal_feed(&rwdt);
    wdt_hal_write_protect_enable(&rwdt);
}

// ------------------------------------------------------------ slow inputs
static void senseTask(void *) {
    analogSetPinAttenuation(PIN_VBUS_SENSE, ADC_6db);   // calibrated to +-10 mV up to 1.6 V
    analogSetPinAttenuation(PIN_PLUG_ID, ADC_11db);
    analogSetPinAttenuation(PIN_CC1_ADC, ADC_11db);
    analogSetPinAttenuation(PIN_CC2_ADC, ADC_11db);
    TickType_t wake = xTaskGetTickCount();
    for (uint32_t n = 0;; n++) {
        plugmV = analogReadMilliVolts(PIN_PLUG_ID);
        uint32_t s = 0;
        for (int i = 0; i < 4; i++) s += analogReadMilliVolts(PIN_VBUS_SENSE);
        railV = s * 0.25f * 0.001f * (139.0f / 39.0f) * railCal;     // R16 100k, R17 39k
        if (n % 50 == 0) { cc1mV = analogReadMilliVolts(PIN_CC1_ADC); cc2mV = analogReadMilliVolts(PIN_CC2_ADC); }
        senseBeat = senseBeat + 1;
        // The web library can wait for ever on a phone that vanished in mid-request. Never during a session.
        if (n % 200 == 0 && webRunning() && int32_t(millis() - webBeat()) > 30000 && status().state == P_IDLE)
            ESP.restart();
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(5));
    }
}

// ------------------------------------------------------------ the 1 kHz task
static void stimTask(void *) {
    static Engine engine;
    static Player player;
    static LedOutput output;
    static LightDelay delay;
    static int32_t pcm[2 * BLOCK];
    LedGate gate;
    AudioGate audio;
    Encoder knob;
    Button button;
    Settings set = settings();
    player.load(set.preset);
    float ramp = 0, railAvg = 5;
    bool oe = false, locked = false, en = false;
    uint32_t senseSeen = 0;
    int senseAge = 1000;
    int32_t clicks = 0;

    watchdog(500);
    for (uint32_t ms = 0;; ms++) {
        Command c;
        while (xQueueReceive(commands, &c, 0) == pdTRUE) {
            switch (c.type) {
                case Command::LIVE: player.live(c.preset.p); break;
                case Command::LOAD: player.load(c.preset); break;
                case Command::TOGGLE: if (!locked) player.toggle(); break;
                case Command::STOP: player.stop(); break;
                case Command::VOLUME: set.volume = c.value; break;
                case Command::BRIGHT: set.bright = c.value; break;
                case Command::EYE_WATTS: set.eyeWatts = c.value; break;
                case Command::TRUST: set.trustSupply = c.value > 0; break;
                case Command::LOCK:                    // before an update: dark and silent now
                    locked = c.value > 0;
                    player.kill();
                    watchdog(locked ? 8000 : 500);     // erasing flash holds this task up
                    break;
            }
        }

        // Knob: turn = volume, press = start/pause, hold and turn = brightness, long press = next.
        int d = knob.step(digitalRead(PIN_ENC_A), digitalRead(PIN_ENC_B));
        KnobEvent k = button.step(!digitalRead(PIN_ENC_SW), d != 0);
        if (d) {
            clicks += d;
            float &v = button.held() ? set.bright : set.volume;
            v = constrain(v + d * 2.0f, 0.0f, 100.0f);
        }
        if (k == K_PRESS && !locked) player.toggle();
        if (k == K_LONG && !locked) player.load(nextPreset(player.chosen()));

        player.step(audio.ready(), engine);
        audio.step(player.wantPower());
        Light light;
        engine.step(player.fade(), volumeGain(set.volume), set.bright * 0.01f, pcm, light);

        size_t done;
        i2s_write(I2S_NUM_0, pcm, sizeof pcm, &done, portMAX_DELAY);   // sets the 1 ms pace
        light = delay.push(light);

        uint32_t seen = senseBeat;
        senseAge = seen == senseSeen ? senseAge + 1 : 0;
        senseSeen = seen;
        railAvg += (railV - railAvg) * 0.005f;
        GateIn in{player.wantPower(), plugmV, railV, bool(digitalRead(PIN_LED_PG)),
                  bool(digitalRead(PIN_LED_FLT_N)), senseAge < 50};
        GateOut g = gate.step(in);
        if (!g.oe) digitalWrite(PIN_LED_OE_N, HIGH);   // off: buffer first, then power
        digitalWrite(PIN_LED_EN, g.en);
        en = g.en;
        ramp = g.light ? min(ramp + 0.001f, 1.0f) : 0; // 1 s soft return after a replug
        Source src = sourceFromCc(cc1mV, cc2mV);
        output.setLimits(set.eyeWatts, peakBudget(src, set.trustSupply, railAvg));
        output.encode(light, ramp, ledBuf);            // also when dark: keeps the averages honest
        if (!g.light) LedOutput::dark(ledBuf);
        if (g.oe) {
            digitalWrite(PIN_LED_OE_N, LOW);
            sendLeds();
        }
        oe = g.oe;
        digitalWrite(PIN_DAC_XSMT, audio.dac());
        digitalWrite(PIN_AMP_EN, audio.amp());
        // Status LED: short blip when idle or paused, slow blink when the light is blocked, off in a session.
        bool blocked = player.wantPower() && gate.reason() != G_OK;
        digitalWrite(PIN_STATUS_LED, blocked ? (ms % 1000 < 100) : player.state() != P_RUN && ms % 3000 < 40);

        portENTER_CRITICAL(&mux);
        shared.state = player.state();
        shared.reason = gate.reason();
        shared.elapsedMs = player.elapsedMs();
        shared.fade = player.fade();
        shared.freq = engine.now().freq;
        shared.set = set;
        shared.set.preset = player.chosen();
        shared.railV = railAvg;
        shared.plugmV = plugmV;
        shared.cc1mV = cc1mV; shared.cc2mV = cc2mV;
        shared.source = src;
        shared.amps = output.amps();
        shared.watts[0] = output.watts(0); shared.watts[1] = output.watts(1);
        shared.limiting = output.limiting();
        shared.ledPower = en; shared.ledBuffer = oe; shared.ampOn = audio.amp();
        shared.clicks = clicks;
        portEXIT_CRITICAL(&mux);

        while (testHang) {}                            // first-article watchdog test
        stimBeat = ms;
        feed();
    }
}
void hangForTest() { testHang = true; }

// ------------------------------------------------------------ start
// A new image counts as good only after it has run for 10 s; otherwise the old one comes back.
extern "C" bool verifyRollbackLater() { return true; }

void setup() {
    safePins();
    for (int p : {PIN_LED_FLT_N, PIN_LED_PG, PIN_ENC_A, PIN_ENC_B, PIN_ENC_SW}) pinMode(p, INPUT);
    Serial.setTxBufferSize(2048);
    Serial.begin(115200);
    Serial.setTxTimeoutMs(1);                          // 0 would wait for ever once a monitor is closed
    loadSettings();
    commands = xQueueCreate(16, sizeof(Command));
    setupLeds();
    setupAudio();
    xTaskCreatePinnedToCore(senseTask, "sense", 4096, nullptr, 5, nullptr, 0);
    xTaskCreatePinnedToCore(stimTask, "stim", 8192, nullptr, configMAX_PRIORITIES - 2, nullptr, 1);
    setupWeb();
}

void loop() {
    static bool confirmed = false;
    if (!confirmed && stimMillis() > 10000 && webRunning() &&
        (status().state == P_IDLE || status().state == P_PAUSED)) {
        confirmed = true;
        esp_ota_mark_app_valid_cancel_rollback();
        logLine("firmware confirmed");
    }
    loopWeb();
    delay(2);
}
