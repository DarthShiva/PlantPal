PlantPal Plant Library Integration Update
===========================================

Files in this package:
- main.py                 Updated FastAPI backend
- plant_library.py        Ten-plant information library
- static/index.html       Updated dashboard

Installation:
1. Stop the currently running PlantPal server.
2. Back up your existing main.py and static/index.html.
3. Copy the package's main.py into your project root, replacing the old main.py.
4. Copy plant_library.py into the same project root as main.py.
5. Copy static/index.html into your existing static folder, replacing the old index.html.
6. Start PlantPal using your usual START_PLANTPAL.bat or `python main.py`.

New API routes:
- GET  /api/v1/plants
- GET  /api/v1/plants/{plant_id}
- GET  /api/v1/selected-plant
- POST /api/v1/selected-plant  JSON body: {"plant_id":"basil"}

The selected plant is saved in SQLite table `app_settings`, so it survives
browser refreshes and backend restarts.

Existing telemetry, dashboard, history, health and weather routes are retained.

Notes:
- The dashboard currently uses a botanical emoji illustration as the plant
  visual placeholder; plant photographs still need to be sourced/licensed and
  added if you want real photos.
- Research VWC values are informational references, not ESP32 sensor thresholds.
- Sensor calibration and pump automation are not implemented by this update.
- Keep a backup of your current project before replacing files.
