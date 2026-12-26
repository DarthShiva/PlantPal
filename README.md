# PlantPal — Weather, Persistent Telemetry and Smart Care Prototype

## Added in this version
- Local weather card using Open-Meteo (no API key for this prototype): current outdoor temperature, feels-like temperature, humidity, wind, rain probability and daily high/low.
- Weather endpoint: `GET /api/v1/weather?latitude=...&longitude=...`; browser location permission supplies coordinates.
- Persistent local SQLite database (`plantpal.db`) for telemetry. Records survive application restarts.
- Existing telemetry API retained: `POST /api/v1/telemetry`, `GET /api/v1/dashboard`, `GET /api/v1/history`.
- Rule-based care recommendations use selected plant, live soil moisture/temperature/humidity when available, and weather context.
- Existing Overview, Daily Tips and chatbot preview retained. ESP32 telemetry and dashboard-triggered manual watering are included in the Review 3 firmware.

## Start
1. Extract the ZIP into a new folder.
2. Run `START_PLANTPAL.bat` and use the URL it prints (port 8002).
3. Allow location permission for weather, then use Refresh weather if needed.
4. Send actual ESP32 telemetry to `POST /api/v1/telemetry` to enable sensor-informed recommendations.

## Expected telemetry JSON
`soil_raw` is required; the other fields are optional:
```json
{"device_id":"plantpal-esp32","soil_raw":2300,"soil_moisture_pct":42.0,"temperature_c":29.5,"humidity_pct":68.0,"sensor_ok":true}
```
Example values are illustrative. Moisture percentage must be calibrated for your sensor.


## Manual watering control (Review 3)

The dashboard includes a **Water Now · 10 sec** control. It is enabled only while the ESP32 has sent recent telemetry.

### Watering API flow

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/watering` | Queue one fixed 10-second watering command |
| GET | `/api/v1/watering/status` | Dashboard checks device and command status |
| GET | `/api/v1/device/command` | ESP32 polls for a command |
| POST | `/api/v1/device/command/{command_id}/ack` | ESP32 acknowledges started/completed/failed |

The backend rejects commands when the ESP32 is offline, another watering command is active, or the short cooldown is in effect. The ESP32 stores the last handled command ID in non-volatile preferences so a reboot does not replay an already accepted command. The firmware defaults to `PUMP_OUTPUT_ENABLED = false`; set it to `true` only after relay-only tests confirm the input polarity and local timer operation. The relay is switched OFF at boot and a local ESP timer switches it OFF after 10 seconds; this cutoff does not depend on the browser or Wi-Fi remaining connected.

### ESP32 setup

1. Install **ArduinoJson 7.x** in Arduino Library Manager. The Review 3 firmware does not require the DHT11 library.
2. Open `esp32/plantpal_esp32.ino`.
3. Set `WIFI_SSID`, `WIFI_PASSWORD`, and `LAPTOP_IP`.
4. Confirm the laptop and ESP32 are on the same Wi-Fi/hotspot.
5. Start the backend on port **8002** and allow inbound TCP port 8002 through Windows Firewall on the private network.
6. Upload the firmware and open Serial Monitor at 115200 baud. If Wi-Fi drops, the firmware retries reconnection every 10 seconds and logs each attempt.

### Review 3 pin assignment

- Capacitive soil sensor: VCC → 3V3, GND → GND, OUT → GPIO4.
- Optional DHT11 module: VCC → 3V3, GND → GND, DATA → GPIO5.
- Relay module: IN1 → GPIO7, VCC → regulated 5V, GND → ESP32 GND.
- Relay polarity is configured by `RELAY_ACTIVE_LOW` in the firmware. Verify the relay's input logic before connecting the pump. The two-channel module's IN1 is used; IN2 is unused.

**Pump power is separate from ESP32 power.** For a low-voltage DC pump, use a suitable external supply rated for its voltage and startup current. Route supply positive through relay COM and NO to pump positive; connect pump negative to supply negative. Do not power the pump from an ESP32 pin or 3V3 rail. Verify the relay contact rating and module input compatibility first. Add suitable motor suppression if the pump does not already include it.

This is a local-network prototype, not an internet-exposed control system. Do not port-forward the API. Anyone with access to the local API can request watering, so use it only on a trusted private network.

## Limitations
- SQLite is used as a zero-configuration persistent database for now; migration to MySQL can be done once the flow is stable.
- Weather needs internet and browser location permission. Outdoor weather is separate from DHT11 ambient readings.
- Recommendations are general rule-based guidance, not an AI diagnosis. Plant moisture thresholds are not enabled; raw ADC values are shown until the sensor is calibrated in the actual potting medium.
- USB serial reader is not automatically integrated in this ZIP; it must be connected to the exact COM port and firmware output separately.
- End-to-end hardware operation, relay polarity, and pump power compatibility must be bench-tested before attaching the pump.


## This fixed package
Extract this archive into a new folder named `PlantPal_Weather_SmartCare_FIXED`. It runs on port 8002 to avoid accidentally opening an older PlantPal server on port 8001. The overview page includes the Local weather panel and Smart care recommendation panel. Weather requires internet and browser location permission.
