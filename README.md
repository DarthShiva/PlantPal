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
