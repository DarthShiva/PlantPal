/*
 * PlantPal ESP32-S2 firmware — Review 3 hardware integration
 * Board: ESP32-S2-DevKitM-1
 *
 * Soil sensor: 3V3 / GND / AO -> GPIO4 (ADC1)
 * Relay channel 1: IN1 -> GPIO7 (verify 3.3V trigger compatibility)
 * Relay channel 2: unused
 *
 * PUMP_OUTPUT_ENABLED defaults to false. Set true only after relay-only
 * testing confirms the relay input polarity and safe OFF state.
 */
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <esp_timer.h>
#include <driver/gpio.h>

// -------- USER CONFIGURATION --------
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* LAPTOP_IP = "YOUR_LAPTOP_IP";
const char* DEVICE_ID = "plantpal-esp32";

constexpr uint16_t API_PORT = 8002;
constexpr uint8_t SOIL_PIN = 4;       // ADC1_CH3 on ESP32-S2
constexpr uint8_t RELAY_PIN = 7;      // Relay IN1
constexpr bool RELAY_ACTIVE_LOW = true; // Verify on your exact relay module
constexpr bool PUMP_OUTPUT_ENABLED = false; // Enable only after relay-only test

constexpr unsigned long TELEMETRY_INTERVAL_MS = 5000;
constexpr unsigned long COMMAND_POLL_INTERVAL_MS = 1500;
constexpr unsigned long ACK_RETRY_INTERVAL_MS = 1500;
constexpr uint64_t PUMP_RUN_TIME_US = 10000000ULL;

String baseUrl() { return String("http://") + LAPTOP_IP + ":" + String(API_PORT); }
String telemetryUrl() { return baseUrl() + "/api/v1/telemetry"; }
String commandUrl() { return baseUrl() + "/api/v1/device/command?device_id=" + DEVICE_ID; }
String ackUrl(int id) { return baseUrl() + "/api/v1/device/command/" + String(id) + "/ack"; }

Preferences preferences;
esp_timer_handle_t pumpTimer = nullptr;
unsigned long lastTelemetryAt = 0;
unsigned long lastCommandPollAt = 0;
unsigned long lastAckAttemptAt = 0;
bool pumpRunning = false;
volatile bool pumpCutoffFired = false;
int activeCommandId = -1;
int lastHandledCommandId = 0;
bool startedAckPending = false;
bool completedAckPending = false;
bool failedAckPending = false;
int lastSoilRaw = 0;

void relayWriteOffFromTimer() {
  gpio_set_level((gpio_num_t)RELAY_PIN, RELAY_ACTIVE_LOW ? 1 : 0);
  pumpCutoffFired = true;
}

void pumpTimerCallback(void* arg) {
  relayWriteOffFromTimer();
}

void relayOff() {
  if (PUMP_OUTPUT_ENABLED) digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? HIGH : LOW);
  pumpRunning = false;
}

void relayOn() {
  if (PUMP_OUTPUT_ENABLED) digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? LOW : HIGH);
  pumpRunning = true;
}

bool postAcknowledgement(int commandId, const char* status, const char* message) {
  if (WiFi.status() != WL_CONNECTED || commandId < 0) return false;
  HTTPClient http;
  http.setTimeout(1800);
  if (!http.begin(ackUrl(commandId))) return false;
  http.addHeader("Content-Type", "application/json");
  StaticJsonDocument<256> doc;
  doc["device_id"] = DEVICE_ID;
  doc["status"] = status;
  doc["message"] = message;
  String body;
  serializeJson(doc, body);
  int code = http.POST(body);
  http.end();
  Serial.printf("[ACK] %s command #%d -> HTTP %d\n", status, commandId, code);
  return code >= 200 && code < 300;
}

void serviceAcknowledgements() {
  if (WiFi.status() != WL_CONNECTED) return;
  unsigned long now = millis();
  if (now - lastAckAttemptAt < ACK_RETRY_INTERVAL_MS) return;
  lastAckAttemptAt = now;

  if (failedAckPending) {
    if (postAcknowledgement(activeCommandId, "failed", "Pump output disabled; relay has not been activated")) {
      failedAckPending = false;
      activeCommandId = -1;
    }
    return;
  }
  if (startedAckPending) {
    if (postAcknowledgement(activeCommandId, "started", "Pump activated; ESP32 local 10-second cutoff armed")) {
      startedAckPending = false;
    }
    return;
  }
  if (completedAckPending && !startedAckPending) {
    if (postAcknowledgement(activeCommandId, "completed", "10-second cycle finished; relay switched OFF locally")) {
      completedAckPending = false;
      activeCommandId = -1;
    }
  }
}

void sendTelemetry() {
  if (WiFi.status() != WL_CONNECTED) return;
  lastSoilRaw = analogRead(SOIL_PIN);

  StaticJsonDocument<256> doc;
  doc["device_id"] = DEVICE_ID;
  doc["soil_raw"] = lastSoilRaw;
  // Do not publish a fabricated percentage before calibration in the actual pot.
  doc["soil_moisture_pct"] = nullptr;
  doc["temperature_c"] = nullptr; // DHT11 is not part of this Review 3 wiring
  doc["humidity_pct"] = nullptr;
  doc["sensor_ok"] = true;

  String body;
  serializeJson(doc, body);
  HTTPClient http;
  http.setTimeout(2500);
  if (!http.begin(telemetryUrl())) return;
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  Serial.printf("[Telemetry] HTTP %d | soil raw ADC=%d\n", code, lastSoilRaw);
  http.end();
}

void pollWateringCommand() {
  if (WiFi.status() != WL_CONNECTED || pumpRunning ||
      startedAckPending || completedAckPending || failedAckPending) return;

  HTTPClient http;
  http.setTimeout(1800);
  if (!http.begin(commandUrl())) return;
  int code = http.GET();

  if (code == HTTP_CODE_OK) {
    StaticJsonDocument<512> doc;
    DeserializationError err = deserializeJson(doc, http.getString());
    if (!err && !doc["command"].isNull()) {
      JsonObject command = doc["command"];
      int commandId = command["id"] | -1;
      const char* action = command["action"] | "";
      int duration = command["duration_seconds"] | 0;
      const char* status = command["status"] | "";
      if (commandId > lastHandledCommandId &&
          strcmp(action, "water") == 0 &&
          duration == 10 &&
          strcmp(status, "dispatched") == 0) {

        // Persist before any actuation so a reboot cannot replay this command.
        lastHandledCommandId = commandId;
        preferences.putInt("last_cmd", lastHandledCommandId);
        activeCommandId = commandId;

        if (!PUMP_OUTPUT_ENABLED) {
          Serial.println("[Safety] Water request received, but pump output is disabled in firmware.");
          failedAckPending = true;
        } else if (pumpTimer == nullptr) {
          failedAckPending = true;
          Serial.println("[Safety] Pump timer unavailable; relay was not activated.");
        } else {
          relayOn();
          pumpCutoffFired = false;
          esp_err_t timerResult = esp_timer_start_once(pumpTimer, PUMP_RUN_TIME_US);
          if (timerResult != ESP_OK) {
            relayOff();
            failedAckPending = true;
            Serial.printf("[Safety] Could not arm local pump timer: %d\n", (int)timerResult);
          } else {
            startedAckPending = true;
            Serial.printf("[Pump] ON for 10 seconds; command #%d\n", commandId);
          }
        }
      }
    }
  } else if (code > 0) {
    Serial.printf("[Command] Poll HTTP %d\n", code);
  }
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(500);

  if (PUMP_OUTPUT_ENABLED) {
    pinMode(RELAY_PIN, OUTPUT);
    digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? HIGH : LOW);
  } else {
    // High impedance until the relay module's trigger logic is verified.
    pinMode(RELAY_PIN, INPUT);
  }

  esp_timer_create_args_t timerArgs = {};
  timerArgs.callback = &pumpTimerCallback;
  timerArgs.name = "plantpal_pump_off";
  esp_err_t timerResult = esp_timer_create(&timerArgs, &pumpTimer);
  if (timerResult != ESP_OK) {
    Serial.printf("[ERROR] Could not create pump safety timer: %d\n", (int)timerResult);
  }

  analogReadResolution(12);
  analogSetPinAttenuation(SOIL_PIN, ADC_11db);
  preferences.begin("plantpal", false);
  lastHandledCommandId = preferences.getInt("last_cmd", 0);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("\nPlantPal ESP32-S2 Review 3 | API %s\n", baseUrl().c_str());
  Serial.println(PUMP_OUTPUT_ENABLED ? "Pump output ENABLED; verify relay before pump power." :
                                      "Pump output DISABLED; sensor telemetry is available.");
}

void loop() {
  if (pumpCutoffFired) {
    pumpCutoffFired = false;
    pumpRunning = false;
    completedAckPending = true;
    Serial.println("[Pump] OFF — local 10-second cutoff fired");
  }

  if (WiFi.status() != WL_CONNECTED) {
    // Retry at a controlled interval instead of calling reconnect on every loop.
    static unsigned long lastWifiTry = 0;
    if (millis() - lastWifiTry > 10000) {
      lastWifiTry = millis();
      Serial.println("[WiFi] disconnected; attempting reconnection...");
      WiFi.reconnect();
    }
    delay(10);
    return;
  }

  unsigned long now = millis();
  if (!pumpRunning && !startedAckPending && !completedAckPending && !failedAckPending &&
      now - lastTelemetryAt >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryAt = now;
    sendTelemetry();
  }

  serviceAcknowledgements();

  if (!pumpRunning && !startedAckPending && !completedAckPending && !failedAckPending &&
      now - lastCommandPollAt >= COMMAND_POLL_INTERVAL_MS) {
    lastCommandPollAt = now;
    pollWateringCommand();
  }
  delay(10);
}
