/*
 * PlantPal ESP32-S2 firmware — v0.6 hardware integration
 * Board: ESP32-S2-DEVKITM-1
 *
 * Configure Wi-Fi credentials and laptop IP before uploading.
 * Moisture percentage is deliberately omitted until calibrated in the real soil.
 * Relay output is disabled by default until its input/logic has been verified.
 */
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

// ---------- USER CONFIGURATION ----------
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* LAPTOP_IP = "192.168.1.100"; // Change to laptop IPv4 address
constexpr uint16_t API_PORT = 8002;

// Capacitive soil sensor: VCC -> 3V3, GND -> GND, AO -> GPIO 1
constexpr uint8_t SOIL_PIN = 1;

// Relay IN1 -> GPIO 15. Confirm this header pin and relay input compatibility first.
constexpr uint8_t RELAY_PIN = 15;
constexpr bool RELAY_ACTIVE_LOW = true; // Typical for many opto-isolated relay boards.
constexpr bool PUMP_OUTPUT_ENABLED = false; // Enable only after relay-only verification.

constexpr unsigned long TELEMETRY_INTERVAL_MS = 5000;
constexpr unsigned long COMMAND_POLL_INTERVAL_MS = 1500;
constexpr unsigned long WIFI_RETRY_INTERVAL_MS = 5000;
constexpr unsigned long PUMP_RUN_TIME_MS = 10000;

String baseUrl() {
  return String("http://") + LAPTOP_IP + ":" + String(API_PORT);
}

unsigned long lastTelemetryAt = 0;
unsigned long lastCommandPollAt = 0;
unsigned long lastWifiAttemptAt = 0;
bool pumpRunning = false;
unsigned long pumpStartedAt = 0;
long activeCommandId = -1;
int lastSoilRaw = 0;

void setRelay(bool on) {
  if (!PUMP_OUTPUT_ENABLED) return;
  digitalWrite(RELAY_PIN, (on == RELAY_ACTIVE_LOW) ? LOW : HIGH);
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  const unsigned long now = millis();
  if (now - lastWifiAttemptAt < WIFI_RETRY_INTERVAL_MS) return;
  lastWifiAttemptAt = now;
  Serial.println("[WiFi] Reconnecting...");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void sendTelemetry() {
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.setTimeout(3000);
  if (!http.begin(baseUrl() + "/api/v1/telemetry")) {
    Serial.println("[HTTP] Could not open telemetry URL");
    return;
  }
  http.addHeader("Content-Type", "application/json");

  // Do not report a made-up calibrated percentage or unavailable DHT11 values.
  String body = "{\"device_id\":\"plantpal-esp32\",\"soil_raw\":" +
                String(lastSoilRaw) +
                ",\"soil_moisture_pct\":null,\"temperature_c\":null,\"humidity_pct\":null,\"sensor_ok\":true}";
  const int code = http.POST(body);
  Serial.printf("[Telemetry] HTTP %d | soil raw=%d\n", code, lastSoilRaw);
  if (code > 0) Serial.println(http.getString());
  http.end();
}

void reportCompletion(long commandId, bool success, const char* detail) {
  if (WiFi.status() != WL_CONNECTED || commandId < 0) return;
  HTTPClient http;
  http.setTimeout(2500);
  const String url = baseUrl() + "/api/v1/device/command/" + String(commandId) + "/complete";
  if (!http.begin(url)) return;
  http.addHeader("Content-Type", "application/json");
  String body = String("{\"success\":") + (success ? "true" : "false") +
                ",\"detail\":\"" + detail + "\"}";
  const int code = http.POST(body);
  Serial.printf("[Command] Completion report HTTP %d\n", code);
  http.end();
}

void pollCommands() {
  if (WiFi.status() != WL_CONNECTED || pumpRunning) return;
  HTTPClient http;
  http.setTimeout(2500);
  const String url = baseUrl() + "/api/v1/device/command?device_id=plantpal-esp32";
  if (!http.begin(url)) return;
  const int code = http.GET();
  if (code == HTTP_CODE_OK) {
    JsonDocument doc;
    const DeserializationError err = deserializeJson(doc, http.getString());
    if (!err && !doc["command"].isNull()) {
      const long id = doc["command"]["id"] | -1;
      const char* action = doc["command"]["action"] | "";
      const unsigned long duration = doc["command"]["duration_ms"] | 0UL;
      if (id >= 0 && String(action) == "water" && duration == PUMP_RUN_TIME_MS) {
        activeCommandId = id;
        if (!PUMP_OUTPUT_ENABLED) {
          Serial.println("[Safety] Water command received; relay output is disabled.");
          reportCompletion(activeCommandId, false, "Pump output disabled pending relay verification");
          activeCommandId = -1;
        } else {
          setRelay(true);
          pumpRunning = true;
          pumpStartedAt = millis();
          Serial.println("[Pump] ON — local 10-second timer started");
        }
      }
    }
  } else if (code > 0) {
    Serial.printf("[Command] Poll HTTP %d\n", code);
  }
  http.end();
}

void setup() {
  // Inactive relay state is applied before networking starts.
  if (PUMP_OUTPUT_ENABLED) {
    pinMode(RELAY_PIN, OUTPUT);
    digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? HIGH : LOW);
  } else {
    // Keep the relay signal high-impedance until trigger logic is verified.
    pinMode(RELAY_PIN, INPUT);
  }
  Serial.begin(115200);
  delay(800);
  analogReadResolution(12);
  analogSetPinAttenuation(SOIL_PIN, ADC_11db);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttemptAt = millis();

  Serial.println("\nPlantPal ESP32-S2 v0.6 starting");
  Serial.printf("API base: %s\n", baseUrl().c_str());
  Serial.println("Pump output disabled until relay input has been verified.");
}

void loop() {
  const unsigned long now = millis();

  // Local timer runs independently of Wi-Fi/browser state.
  if (pumpRunning && now - pumpStartedAt >= PUMP_RUN_TIME_MS) {
    setRelay(false);
    pumpRunning = false;
    Serial.println("[Pump] OFF — 10-second local timer complete");
    reportCompletion(activeCommandId, true, "Pump switched off by ESP32 local timer");
    activeCommandId = -1;
  }

  connectWiFi();

  if (!pumpRunning && now - lastTelemetryAt >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryAt = now;
    lastSoilRaw = analogRead(SOIL_PIN);
    Serial.printf("[Sensor] Soil raw ADC: %d\n", lastSoilRaw);
    sendTelemetry();
  }

  if (now - lastCommandPollAt >= COMMAND_POLL_INTERVAL_MS) {
    lastCommandPollAt = now;
    pollCommands();
  }

  delay(10);
}
