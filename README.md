# PlantPal — Weather, Persistent Telemetry and Smart Care Prototype

## Added in this version
- Local weather card using Open-Meteo (no API key for this prototype): current outdoor temperature, feels-like temperature, humidity, wind, rain probability and daily high/low.
- Weather endpoint: `GET /api/v1/weather?latitude=...&longitude=...`; browser location permission supplies coordinates.
- Persistent local SQLite database (`plantpal.db`) for telemetry. Records survive application restarts.
- Existing telemetry API retained: `POST /api/v1/telemetry`, `GET /api/v1/dashboard`, `GET /api/v1/history`.
- Rule-based care recommendations use selected plant, live soil moisture/temperature/humidity when available, and weather context.
- Existing Overview, Daily Tips, chatbot preview and ESP32 firmware template retained.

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

## Limitations
- SQLite is used as a zero-configuration persistent database for now; migration to MySQL can be done once the flow is stable.
- Weather needs internet and browser location permission. Outdoor weather is separate from DHT11 ambient readings.
- Recommendations are general rule-based guidance, not an AI diagnosis. Plant moisture thresholds are starter values and must be calibrated.
- USB serial reader is not automatically integrated in this ZIP; it must be connected to the exact COM port and firmware output separately.
- End-to-end hardware operation has not been independently verified.


## This fixed package
Extract this archive into a new folder named `PlantPal_Weather_SmartCare_FIXED`. It runs on port 8002 to avoid accidentally opening an older PlantPal server on port 8001. The overview page includes the Local weather panel and Smart care recommendation panel. Weather requires internet and browser location permission.

## Hardware integration v0.6

### What's added
- ESP32-S2 telemetry firmware posts the raw capacitive soil-moisture ADC reading to FastAPI on port **8002**.
- The moisture percentage is sent as `null` until the sensor is calibrated in the actual potting medium. The dashboard displays the raw ADC value and does not plot uncalibrated readings as a percentage.
- The dashboard has a manual **Water now · 10 sec** control.
- Watering requests are queued in SQLite. The ESP32 polls for commands, runs a local 10-second timer, switches its relay output off locally, and reports the result.
- The backend allows one active command at a time and applies a 60-second request cooldown.
- DHT11 readings are deferred in this first firmware milestone; temperature and humidity are sent as null rather than simulated.

### Firmware setup
1. Install Arduino IDE and the ESP32 board package. Select the ESP32-S2 DevKitM-1 / matching ESP32-S2 board.
2. Install **ArduinoJson 7.x** in Arduino Library Manager.
3. Open `esp32/plantpal_esp32.ino`.
4. Set `WIFI_SSID`, `WIFI_PASSWORD`, and `LAPTOP_IP`. The laptop and ESP32 must be connected to the same Wi-Fi/hotspot.
5. Keep `PUMP_OUTPUT_ENABLED = false` for the initial upload and moisture-sensor test.
6. Run PlantPal; Uvicorn must listen on `0.0.0.0:8002`. Allow Python/Uvicorn through Windows Firewall for private networks if prompted.
7. Open Serial Monitor at **115200 baud**. Confirm the ESP32 joins Wi-Fi and telemetry POST returns HTTP 200.
8. Verify relay input voltage/trigger polarity with the relay only. Only after this is confirmed should the relay output be enabled in firmware and the pump supply connected.

### Pin plan
- Capacitive moisture sensor: **VCC → 3V3**, **GND → GND**, **AO → GPIO 1** (ADC1 input on ESP32-S2).
- Relay control signal: **IN1 → GPIO 15** (proposed; keep pump output disabled until the actual relay input is tested).
- Relay channel 2 is unused.
- DHT11 is not enabled in this firmware build.

### Safety and verification notes
- The firmware defaults to `PUMP_OUTPUT_ENABLED = false`. In this state it does not drive the relay GPIO and any received watering command is reported as failed with an explanatory status.
- The relay board's control/power header and JD-VCC arrangement must be wired according to the exact module markings. Do not assume its inputs accept 3.3V logic until verified.
- Never connect the pump directly to an ESP32 GPIO. Confirm pump polarity and supply before wiring COM/NO. The pump's stated 3–9V range and 120–230mA operating current do not establish its startup current.
- The rectangular 9V battery may sag under motor startup load. Check its voltage and pump behaviour with the multimeter; do not leave the pump running unattended.
- The ESP32 shuts off the relay locally after the 10-second interval. Backend reporting happens after shutoff and may be delayed if Wi-Fi is unavailable.
- End-to-end hardware operation is still pending physical integration and testing.

### New API routes
- `POST /api/v1/watering/command` — queue a fixed 10-second manual watering request.
- `GET /api/v1/device/command?device_id=plantpal-esp32` — ESP32 claims the next pending command.
- `POST /api/v1/device/command/{command_id}/complete` — ESP32 reports completion/failure.
- `GET /api/v1/watering/status` — dashboard reads the most recent watering status.

Official board reference: [Espressif ESP32-S2-DevKitM-1 documentation](https://docs.espressif.com/projects/esp-idf/en/v5.1/esp32s2/hw-reference/esp32s2/user-guide-devkitm-1.html).
