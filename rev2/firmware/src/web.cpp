// Phone page, WiFi, settings, updates, USB log.
#include <Arduino.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <Update.h>
#include <WebServer.h>
#include <WiFi.h>
#include <cstdarg>
#include <esp_ota_ops.h>

#include "app.h"
#include "page.h"

using namespace core;

namespace {
constexpr int USER_SLOTS = 8;
constexpr uint16_t PRESET_VERSION = 1;      // raise when struct Preset changes
struct Stored { uint16_t version, used; Preset p; };

WebServer server(80);
DNSServer dns;
Preferences nvs;
portMUX_TYPE listMux = portMUX_INITIALIZER_UNLOCKED;
Preset user[USER_SLOTS];
bool used[USER_SLOTS];
Settings cfg;
String apName, password;
volatile uint32_t beat = 0;
volatile bool running = false;
bool apMode = false, updating = false, updateOk = false;
uint32_t restartAt = 0;

char logBuf[60][100];
uint32_t logCount = 0;

int listCount() {
    int n; factoryPresets(n);
    for (bool u : used) n += u;
    return n;
}
bool listGet(int i, Preset &out) {          // factory presets first, then the user's
    int n; const Preset *f = factoryPresets(n);
    if (i < 0) return false;
    if (i < n) { out = f[i]; return true; }
    i -= n;
    for (int k = 0; k < USER_SLOTS; k++)
        if (used[k] && i-- == 0) { out = user[k]; return true; }
    return false;
}

// Flash may be written only while nothing plays.
bool quiet() { PlayState s = status().state; return s == P_IDLE || s == P_PAUSED; }

void reply(int code, const char *text) { server.send(code, "text/plain", text); }

// Changes need a header that other web sites cannot make a browser send.
bool allowed() {
    if (server.header("X-Goggle") == "1") return true;
    reply(403, "missing X-Goggle header");
    return false;
}
float arg(const char *n, float now) { return server.hasArg(n) ? server.arg(n).toFloat() : now; }

void presetFromArgs(Preset &p) {
    Params &q = p.p;
    float before = q.freq;
    q.freq = arg("freq", q.freq);
    p.f0 = arg("f0", server.hasArg("freq") && q.freq != before ? q.freq : p.f0);
    p.f2 = arg("f2", server.hasArg("freq") && q.freq != before ? q.freq : p.f2);
    q.duty = arg("duty", q.duty * 100) / 100;
    q.soft = arg("soft", q.soft * 100) / 100;
    q.phase = arg("phase", q.phase * 360) / 360;
    q.jitter = arg("jitter", q.jitter * 100) / 100;
    q.carrier = arg("carrier", q.carrier);
    q.binaural = arg("binaural", q.binaural * 100) / 100;
    q.monaural = arg("monaural", q.monaural * 100) / 100;
    q.iso = arg("iso", q.iso * 100) / 100;
    q.noise = arg("noise", q.noise * 100) / 100;
    q.wave = uint8_t(constrain(arg("wave", q.wave), 0.0f, 2.0f));
    q.noiseType = uint8_t(constrain(arg("noiseType", q.noiseType), 0.0f, 2.0f));
    if (server.hasArg("left")) q.left = rgbFromHex(strtoul(server.arg("left").c_str(), nullptr, 16));
    if (server.hasArg("right")) q.right = rgbFromHex(strtoul(server.arg("right").c_str(), nullptr, 16));
    p.minutes = uint16_t(constrain(arg("minutes", p.minutes), 0.0f, 120.0f));
    p.fadeSec = uint16_t(constrain(arg("fade", p.fadeSec), 5.0f, 120.0f));
    if (server.hasArg("name")) strlcpy(p.name, server.arg("name").c_str(), sizeof p.name);
    clampPreset(p);
}

void sendStatus() {
    static const char *STATE[] = {"idle", "running", "paused", "chime"};
    static const char *SOURCE[] = {"unknown", "default USB", "1.5 A", "3 A"};
    Status s = status();
    const Preset &p = s.set.preset;
    const Params &q = p.p;
    static char b[1400];
    snprintf(b, sizeof b,
        "{\"state\":\"%s\",\"light\":\"%s\",\"lightOk\":%s,\"elapsed\":%u,\"fade\":%.2f,\"now\":%.2f,"
        "\"volume\":%.0f,\"bright\":%.0f,\"rail\":%.3f,\"plug\":%.0f,\"cc1\":%.0f,\"cc2\":%.0f,\"source\":\"%s\","
        "\"amps\":%.3f,\"wl\":%.2f,\"wr\":%.2f,\"limiting\":%s,\"clicks\":%d,\"eyeWatts\":%.2f,\"trust\":%s,"
        "\"name\":\"%s\",\"minutes\":%u,\"fadeSec\":%u,\"f0\":%.2f,\"f2\":%.2f,"
        "\"p\":{\"freq\":%.2f,\"duty\":%.0f,\"soft\":%.0f,\"phase\":%.0f,\"jitter\":%.0f,\"carrier\":%.0f,"
        "\"binaural\":%.0f,\"monaural\":%.0f,\"iso\":%.0f,\"noise\":%.0f,\"wave\":%u,\"noiseType\":%u,"
        "\"left\":\"%06x\",\"right\":\"%06x\"}}",
        STATE[s.state], reasonText(s.reason), s.reason == G_OK || s.reason == G_IDLE ? "true" : "false",
        unsigned(s.elapsedMs / 1000), s.fade, s.freq, s.set.volume, s.set.bright, s.railV, s.plugmV, s.cc1mV,
        s.cc2mV, SOURCE[s.source], s.amps, s.watts[0], s.watts[1], s.limiting ? "true" : "false", int(s.clicks),
        s.set.eyeWatts, s.set.trustSupply ? "true" : "false", p.name, p.minutes, p.fadeSec, p.f0, p.f2,
        q.freq, q.duty * 100, q.soft * 100, q.phase * 360, q.jitter * 100, q.carrier, q.binaural * 100,
        q.monaural * 100, q.iso * 100, q.noise * 100, q.wave, q.noiseType, unsigned(hexFromRgb(q.left)),
        unsigned(hexFromRgb(q.right)));
    server.sendHeader("Cache-Control", "no-store");
    server.send(200, "application/json", b);
}

void sendPresets() {
    int nf; factoryPresets(nf);
    String out = "[";
    Preset p;
    for (int i = 0; listGet(i, p); i++) {
        char b[96];
        snprintf(b, sizeof b, "%s{\"name\":\"%s\",\"minutes\":%u,\"mine\":%s}", i ? "," : "", p.name, p.minutes,
                 i >= nf ? "true" : "false");
        out += b;
    }
    server.send(200, "application/json", out + "]");
}

void doCommand() {
    if (!allowed()) return;
    String a = server.arg("a");
    Command c{};
    c.value = server.arg("v").toFloat();
    if (a == "toggle") c.type = Command::TOGGLE;
    else if (a == "stop") c.type = Command::STOP;
    else if (a == "volume" || a == "bright") {
        c.type = a == "volume" ? Command::VOLUME : Command::BRIGHT;
        if (!(c.value >= 0 && c.value <= 100)) return reply(400, "0 to 100");
    } else if (a == "load") {
        c.type = Command::LOAD;
        if (!listGet(server.arg("v").toInt(), c.preset)) return reply(404, "no such preset");
    } else if (a == "live") {
        c.type = Command::LIVE;
        c.preset = status().set.preset;
        presetFromArgs(c.preset);
    } else return reply(400, "unknown command");
    send(c) ? reply(200, "ok") : reply(503, "busy");
}

void storeSlot(int k) {
    char key[4] = {'u', char('0' + k), 0};
    Stored s{};
    s.version = PRESET_VERSION; s.used = used[k]; s.p = user[k];
    nvs.putBytes(key, &s, sizeof s);
}
const char *BUSY = "stop or pause the session first";

void savePreset() {
    if (!allowed()) return;
    if (!quiet()) return reply(409, BUSY);
    Preset p = status().set.preset;
    presetFromArgs(p);
    int nf;
    const Preset *f = factoryPresets(nf);
    for (int i = 0; i < nf; i++)            // sessions are found by name, so names must differ
        if (!strcmp(f[i].name, p.name)) return reply(409, "that name is built in: type another name");
    int slot = -1;
    for (int k = 0; k < USER_SLOTS; k++) if (used[k] && !strcmp(user[k].name, p.name)) slot = k;
    for (int k = 0; k < USER_SLOTS && slot < 0; k++) if (!used[k]) slot = k;
    if (slot < 0) return reply(507, "all 8 of your presets are in use");
    portENTER_CRITICAL(&listMux);
    user[slot] = p; used[slot] = true;
    portEXIT_CRITICAL(&listMux);
    storeSlot(slot);
    if (status().state == P_PAUSED) return reply(200, "saved; the paused session is unchanged");
    Command c{}; c.type = Command::LOAD; c.preset = p;
    send(c);
    reply(200, "saved");
}
void deletePreset() {
    if (!allowed()) return;
    if (!quiet()) return reply(409, BUSY);
    for (int k = 0; k < USER_SLOTS; k++)
        if (used[k] && server.arg("name") == user[k].name) {
            portENTER_CRITICAL(&listMux);
            used[k] = false;
            portEXIT_CRITICAL(&listMux);
            storeSlot(k);
            return reply(200, "deleted");
        }
    reply(404, "not one of your presets");
}

void saveSettings() {
    if (!allowed()) return;
    if (!quiet()) return reply(409, BUSY);
    Status s = status();
    if (server.hasArg("eyeWatts")) {
        float w = server.arg("eyeWatts").toFloat();
        if (!(w >= 0.05f && w <= EYE_W_MAX)) return reply(400, "0.05 to 1 W");
        cfg.eyeWatts = w;
        nvs.putFloat("watts", w);
        Command c{}; c.type = Command::EYE_WATTS; c.value = w; send(c);
    }
    if (server.hasArg("trust")) {
        cfg.trustSupply = server.arg("trust") == "1";
        nvs.putBool("trust", cfg.trustSupply);
        Command c{}; c.type = Command::TRUST; c.value = cfg.trustSupply; send(c);
    }
    if (server.hasArg("volts")) {           // multimeter reading on test pad TP4
        float v = server.arg("volts").toFloat(), k = v / s.railV * cfg.railCal;
        if (!(v > 4 && v < 5.6f && k > 0.95f && k < 1.05f)) return reply(400, "more than 5 % off: check the reading");
        cfg.railCal = k;
        nvs.putFloat("cal", k);
        setRailCal(k);
    }
    if (server.hasArg("ssid")) {            // an empty name goes back to the box's own network
        String id = server.arg("ssid"), pw = server.arg("pass");
        if (id.length() > 32 || pw.length() > 63 || (pw.length() && pw.length() < 8)) return reply(400, "check name and password length");
        nvs.putString("ssid", id);
        nvs.putString("pass", pw);
        restartAt = millis() + 1500;
        return reply(200, "saved, restarting");
    }
    reply(200, "saved");
}

void lock(bool on) { Command c{}; c.type = Command::LOCK; c.value = on; send(c); }
void updateData() {
    HTTPUpload &u = server.upload();
    beat = millis();
    if (u.status == UPLOAD_FILE_START) {
        updateOk = false;
        updating = server.header("X-Goggle") == "1" && server.authenticate("goggle", password.c_str());
        if (!updating) return;
        logLine("update started");
        lock(true);                         // dark and silent before the first flash erase
        delay(100);
        if (!Update.begin(UPDATE_SIZE_UNKNOWN)) { updating = false; lock(false); }
    } else if (updating && u.status == UPLOAD_FILE_WRITE) {
        if (Update.write(u.buf, u.currentSize) != u.currentSize) { Update.abort(); updating = false; lock(false); }
    } else if (updating && u.status == UPLOAD_FILE_END) {
        updateOk = Update.end(true);
        updating = false;
        if (updateOk) restartAt = millis() + 3000;   // even if the phone is gone before the reply
        else lock(false);
    } else if (updating && u.status == UPLOAD_FILE_ABORTED) {
        Update.abort();
        updating = false;
        lock(false);
    }
}
void updateDone() {
    if (!allowed()) return;
    if (!server.authenticate("goggle", password.c_str())) return server.requestAuthentication();
    if (!updateOk) { logLine("update failed: %s", Update.errorString()); return reply(500, "update failed, old firmware kept"); }
    logLine("update written, restarting");
    reply(200, "updated, restarting");
    restartAt = millis() + 1000;
}

void sendLog() {
    String out;
    uint32_t from = logCount > 60 ? logCount - 60 : 0;
    for (uint32_t i = from; i < logCount; i++) { out += logBuf[i % 60]; out += '\n'; }
    server.send(200, "text/plain", out);
}

void banner() {                             // the only place the password is shown: the USB cable
    Serial.printf("\nGoggle box. WiFi: %s  password: %s\n", apMode ? apName.c_str() : WiFi.SSID().c_str(),
                  apMode ? password.c_str() : "(your network's)");
    Serial.printf("Page: http://%s/  update login: goggle / %s\n", (apMode ? WiFi.softAPIP() : WiFi.localIP()).toString().c_str(), password.c_str());
    Serial.println("Keys: i = this text, s = status, H = hang on purpose (watchdog test), F = forget the home WiFi");
}
void usbKeys() {
    if (!Serial.available()) return;
    int k = Serial.read();
    if (k == 'i') banner();
    if (k == 'H') { Serial.println("hanging now; the box must restart within a second"); hangForTest(); }
    if (k == 'F' && quiet()) { nvs.remove("ssid"); nvs.remove("pass"); Serial.println("restarting"); restartAt = millis() + 500; }
    if (k == 's') {
        Status s = status();
        Serial.printf("state %d, light: %s, rail %.3f V, plug %.0f mV, CC %.0f/%.0f mV, LED power %d buffer %d, amp %d, %.3f A, knob %d\n",
                      s.state, reasonText(s.reason), s.railV, s.plugmV, s.cc1mV, s.cc2mV, s.ledPower, s.ledBuffer, s.ampOn, s.amps, int(s.clicks));
    }
}
}  // namespace

void logLine(const char *fmt, ...) {
    char *l = logBuf[logCount % 60];
    int n = snprintf(l, 100, "%lu.%03lu ", millis() / 1000, millis() % 1000);
    va_list a;
    va_start(a, fmt);
    vsnprintf(l + n, 100 - n, fmt, a);
    va_end(a);
    logCount++;
    Serial.println(l);
}

void loadSettings() {
    nvs.begin("goggle", false);
    int n;
    cfg = {50, 60, nvs.getFloat("watts", EYE_W_DEFAULT), nvs.getFloat("cal", 1), nvs.getBool("trust", false), factoryPresets(n)[0]};
    if (!(cfg.eyeWatts >= 0.05f && cfg.eyeWatts <= EYE_W_MAX)) cfg.eyeWatts = EYE_W_DEFAULT;
    if (!(cfg.railCal > 0.95f && cfg.railCal < 1.05f)) cfg.railCal = 1;
    setRailCal(cfg.railCal);
    for (int k = 0; k < USER_SLOTS; k++) {
        char key[4] = {'u', char('0' + k), 0};
        Stored s{};
        used[k] = nvs.getBytesLength(key) == sizeof s && nvs.getBytes(key, &s, sizeof s) == sizeof s &&
                  s.version == PRESET_VERSION && s.used;
        if (used[k]) { user[k] = s.p; clampPreset(user[k]); }
    }
    password = nvs.getString("appw", "");
}
Settings settings() { return cfg; }

Preset nextPreset(const Preset &now) {
    Preset p = now;
    portENTER_CRITICAL(&listMux);
    int n = listCount(), at = -1;
    for (int i = 0; i < n; i++) if (listGet(i, p) && !strcmp(p.name, now.name)) at = i;
    listGet((at + 1) % n, p);
    portEXIT_CRITICAL(&listMux);
    return p;
}

void setupWeb() {
    logLine("firmware built %s %s, reset reason %d", __DATE__, __TIME__, int(esp_reset_reason()));
    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    if (password.length() < 8) {            // first start: a password of its own for every box
        char b[11];
        for (int i = 0; i < 10; i++) b[i] = '0' + esp_random() % 10;
        b[10] = 0;
        password = b;
        nvs.putString("appw", password);
    }
    char name[24];
    snprintf(name, sizeof name, "Goggle-%04X", unsigned(ESP.getEfuseMac() >> 32) & 0xffff);
    apName = name;
    String ssid = nvs.getString("ssid", "");
    if (ssid.length()) {
        WiFi.setHostname("goggle");
        WiFi.begin(ssid.c_str(), nvs.getString("pass", "").c_str());
        for (int i = 0; i < 150 && WiFi.status() != WL_CONNECTED; i++) delay(100);
    }
    apMode = WiFi.status() != WL_CONNECTED;
    if (apMode) {
        WiFi.mode(WIFI_AP);
        WiFi.softAP(apName.c_str(), password.c_str());
        dns.start(53, "*", WiFi.softAPIP());   // the page opens by itself on most phones
    } else {
        WiFi.setAutoReconnect(true);
    }
    WiFi.setSleep(false);
    MDNS.begin("goggle");

    static const char *want[] = {"X-Goggle"};
    server.collectHeaders(want, 1);
    server.on("/", HTTP_GET, [] { server.send_P(200, "text/html", PAGE); });
    server.on("/api/status", HTTP_GET, sendStatus);
    server.on("/api/presets", HTTP_GET, sendPresets);
    server.on("/api/cmd", HTTP_POST, doCommand);
    server.on("/api/save", HTTP_POST, savePreset);
    server.on("/api/delete", HTTP_POST, deletePreset);
    server.on("/api/settings", HTTP_POST, saveSettings);
    server.on("/log", HTTP_GET, sendLog);
    server.on("/update", HTTP_POST, updateDone, updateData);
    server.onNotFound([] {
        if (!apMode) return reply(404, "not found");
        server.sendHeader("Location", "http://192.168.4.1/");
        reply(302, "");
    });
    server.begin();
    beat = millis();
    running = true;
    logLine("%s ready", apMode ? "own WiFi" : "home WiFi");
    banner();
}
bool webRunning() { return running; }
uint32_t webBeat() { return beat; }

void loopWeb() {
    beat = millis();
    if (apMode) dns.processNextRequest();
    server.handleClient();
    usbKeys();
    if (restartAt && int32_t(millis() - restartAt) >= 0) {
        lock(true);
        delay(50);
        ESP.restart();
    }
    static GateReason last = G_IDLE;
    GateReason r = status().reason;
    if (r != last) { last = r; logLine("light: %s", reasonText(r)); }
}
