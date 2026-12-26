PlantPal — Review 3 installation notes
======================================

Current project files:
- main.py
- plant_library.py
- static/index.html
- esp32/plantpal_esp32.ino
- requirements.txt
- START_PLANTPAL.bat

INSTALL / RUN
1. Stop any older PlantPal server.
2. Pull the latest main branch or download the latest repository ZIP.
3. Run START_PLANTPAL.bat from the project root.
4. The dashboard opens at http://127.0.0.1:8002.
5. Keep the terminal window open while demonstrating.

ESP32 SETUP
1. Install the Espressif ESP32 board package in Arduino IDE.
2. Select the ESP32-S2 DevKitM-1 / matching ESP32-S2 board.
3. Install ArduinoJson 7.x.
4. Open esp32/plantpal_esp32.ino.
5. Set WIFI_SSID, WIFI_PASSWORD and LAPTOP_IP. Laptop and ESP32 must be on the same Wi-Fi/hotspot.
6. Upload firmware and open Serial Monitor at 115200 baud.
7. The firmware retries Wi-Fi reconnection every 10 seconds if disconnected; watch Serial Monitor for [WiFi] messages.
8. Confirm telemetry POST returns HTTP 200 and raw ADC readings appear in the dashboard.

REVIEW 3 PIN PLAN
- Capacitive soil sensor VCC -> ESP32 3V3
- Capacitive soil sensor GND -> ESP32 GND
- Capacitive soil sensor AO -> ESP32 GPIO4
- Relay IN1 -> ESP32 GPIO7, only after confirming 3.3V input compatibility
- Relay IN2 -> unused
- Relay control GND -> ESP32 GND
- Relay supply -> regulated 5V, according to the board's JD-VCC/VCC jumper arrangement
- Pump supply is separate from ESP32 and relay logic supply.

PUMP SAFETY
- Firmware defaults to PUMP_OUTPUT_ENABLED = false. In this mode, dashboard requests are acknowledged as failed and the relay pin remains high-impedance.
- First test the relay module without the pump and verify its OFF state, trigger polarity and 3.3V GPIO compatibility.
- Only then set PUMP_OUTPUT_ENABLED = true, upload again and test relay switching without pump power.
- Connect the pump only after confirming the COM/NO terminal order and a suitable supply for the pump's voltage and startup current.
- Use normally-open contacts so the pump is OFF by default.
- The ESP32 uses a local one-shot 10-second cutoff. Do not rely on the browser or Wi-Fi for pump shutoff.
- Do not power the pump from an ESP32 GPIO or 3V3 pin.
- The rectangular 9V battery may sag at motor startup; measure and observe it with the multimeter and do not leave the pump unattended.

API ENDPOINTS
- GET /api/v1/health
- GET /api/v1/plants
- GET /api/v1/plants/{plant_id}
- GET /api/v1/selected-plant
- POST /api/v1/selected-plant
- POST /api/v1/telemetry
- GET /api/v1/dashboard
- GET /api/v1/history
- GET /api/v1/weather
- POST /api/v1/watering
- GET /api/v1/watering/status
- GET /api/v1/device/command
- POST /api/v1/device/command/{command_id}/ack

Moisture percentage is intentionally null until calibration. The DHT11 is not required for this Review 3 firmware build.
