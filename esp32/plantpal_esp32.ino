#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <esp_timer.h>
#include <driver/gpio.h>
#include <DHT.h>

// PlantPal Review 3 firmware
// Libraries: ArduinoJson, DHT sensor library by Adafruit, Adafruit Unified Sensor
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* LAPTOP_IP = "YOUR_LAPTOP_IP";
const char* DEVICE_ID = "plantpal-esp32";

String telemetryUrl() { return String("http://") + LAPTOP_IP + ":8002/api/v1/telemetry"; }
String commandUrl() { return String("http://") + LAPTOP_IP + ":8002/api/v1/device/command?device_id=" + DEVICE_ID; }
String ackUrl(int id) { return String("http://") + LAPTOP_IP + ":8002/api/v1/device/command/" + id + "/ack"; }

#define SOIL_PIN 4
#define DHT_PIN 5
#define DHT_TYPE DHT11
#define RELAY_PIN 7

// Most common relay boards are active LOW. Change to false only if your
// relay module is confirmed active HIGH.
const bool RELAY_ACTIVE_LOW = true;
const int DRY_RAW = 3000; // EXAMPLE only: calibrate with your sensor and soil
const int WET_RAW = 1400; // EXAMPLE only: calibrate with your sensor and soil

const unsigned long TELEMETRY_INTERVAL_MS = 5000;
const unsigned long COMMAND_POLL_INTERVAL_MS = 1500;
const uint32_t WATER_DURATION_MS = 10000;

DHT dht(DHT_PIN, DHT_TYPE);
Preferences preferences;
esp_timer_handle_t pumpTimer = nullptr;
unsigned long lastTelemetry = 0;
unsigned long lastCommandPoll = 0;
bool pumpRunning = false;
int activeCommandId = -1;

void relayOff() {
  digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? HIGH : LOW);
  pumpRunning = false;
  activeCommandId = -1;
}

void relayOn() {
  digitalWrite(RELAY_PIN, RELAY_ACTIVE_LOW ? LOW : HIGH);
  pumpRunning = true;
}

// Runs independently of HTTP/Wi-Fi calls. It turns the relay off after
// exactly 10 seconds even if the main loop is waiting on a network request.
void pumpTimerCallback(void* arg) {
  gpio_set_level((gpio_num_t)RELAY_PIN, RELAY_ACTIVE_LOW ? 1 : 0);
}

void postAcknowledgement(int commandId, const char* status, const char* message) {
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.setTimeout(1200);
  http.begin(ackUrl(commandId));
  http.addHeader("Content-Type", "application/json");
  StaticJsonDocument<256> doc;
  doc["device_id"] = DEVICE_ID;
  doc["status"] = status;
  doc["message"] = message;
  String body;
  serializeJson(doc, body);
  http.POST(body);
  http.end();
}

float moisturePct(int raw) {
  float p = (float)(DRY_RAW - raw) * 100.0f / (DRY_RAW - WET_RAW);
  return constrain(p, 0.0f, 100.0f);
}

void sendTelemetry() {
  if (WiFi.status() != WL_CONNECTED) return;
  int raw = analogRead(SOIL_PIN);
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  bool dhtOk = !isnan(t) && !isnan(h);

  StaticJsonDocument<256> doc;
  doc["device_id"] = DEVICE_ID;
  doc["soil_raw"] = raw;
  doc["soil_moisture_pct"] = moisturePct(raw);
  // Soil sensing is independent of the optional DHT11.
  doc["sensor_ok"] = true;
  if (dhtOk) {
    doc["temperature_c"] = t;
    doc["humidity_pct"] = h;
  } else {
    doc["temperature_c"] = nullptr;
    doc["humidity_pct"] = nullptr;
  }
  String body;
  serializeJson(doc, body);

  HTTPClient http;
  http.setTimeout(1500);
  http.begin(telemetryUrl());
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  Serial.printf("Telemetry POST status=%d soil_raw=%d\n", code, raw);
  http.end();
}

void checkForWateringCommand() {
  if (WiFi.status() != WL_CONNECTED || pumpRunning) return;

  HTTPClient http;
  http.setTimeout(1200);
  http.begin(commandUrl());
  int code = http.GET();
  if (code == 200) {
    StaticJsonDocument<512> doc;
    DeserializationError err = deserializeJson(doc, http.getString());
    if (!err && !doc["command"].isNull()) {
      JsonObject command = doc["command"];
      int commandId = command["id"] | -1;
      const char* action = command["action"] | "";
      int duration = command["duration_seconds"] | 0;
      const char* status = command["status"] | "";

      int lastHandled = preferences.getInt("last_cmd", 0);
      bool eligible = commandId > lastHandled &&
                      strcmp(action, "water") == 0 &&
                      duration == 10 &&
                      (strcmp(status, "dispatched") == 0);

      if (eligible) {
        // Persist before activation: a reboot cannot replay this command.
        preferences.putInt("last_cmd", commandId);
        activeCommandId = commandId;
        relayOn();
        esp_timer_stop(pumpTimer);
        esp_timer_start_once(pumpTimer, (uint64_t)WATER_DURATION_MS * 1000ULL);
        postAcknowledgement(commandId, "started", "Pump activated; local 10-second cutoff armed");
        Serial.printf("Watering command #%d started\n", commandId);
      }
    }
  }
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(500);

  // Set safe relay OFF state before connecting to Wi-Fi.
  pinMode(RELAY_PIN, OUTPUT);
  relayOff();

  esp_timer_create_args_t timerArgs = {};
  timerArgs.callback = &pumpTimerCallback;
  timerArgs.name = "plantpal_pump_off";
  esp_timer_create(&timerArgs, &pumpTimer);

  analogReadResolution(12);
  dht.begin();
  preferences.begin("plantpal", false);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to Wi-Fi");
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(400);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("Wi-Fi not connected; relay remains OFF.");
  }
}

void loop() {
  // The esp_timer hardware service switches the relay OFF independently.
  if (pumpRunning && !esp_timer_is_active(pumpTimer)) {
    // Timer callback already switched the physical output off.
    pumpRunning = false;
    int finishedId = activeCommandId;
    activeCommandId = -1;
    if (finishedId > 0) {
      postAcknowledgement(finishedId, "completed", "10-second watering cycle finished; relay switched OFF");
      Serial.printf("Watering command #%d completed\n", finishedId);
    }
  }

  if (WiFi.status() != WL_CONNECTED) {
    WiFi.reconnect();
    delay(20);
    return;
  }

  unsigned long now = millis();
  if (now - lastTelemetry >= TELEMETRY_INTERVAL_MS) {
    lastTelemetry = now;
    sendTelemetry();
  }
  if (now - lastCommandPoll >= COMMAND_POLL_INTERVAL_MS) {
    lastCommandPoll = now;
    checkForWateringCommand();
  }
  delay(10);
}
