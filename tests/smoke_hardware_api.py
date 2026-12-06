"""Offline smoke test for PlantPal telemetry and watering command endpoints."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

import main
from main import Telemetry, WateringCompletion


def expect_http_error(call, expected_status):
    try:
        call()
    except HTTPException as exc:
        assert exc.status_code == expected_status, (exc.status_code, expected_status)
    else:
        raise AssertionError(f"Expected HTTP {expected_status}")


def run():
    original_db_path = main.DB_PATH
    with TemporaryDirectory() as temp_dir:
        try:
            main.DB_PATH = Path(temp_dir) / "plantpal-test.db"
            main.init_db()

            queued = main.queue_watering_command()
            assert queued["queued"] is True
            assert queued["duration_ms"] == 10000

            # A second request cannot be queued while one is already pending.
            expect_http_error(main.queue_watering_command, 409)

            claimed = main.get_device_command(device_id="plantpal-esp32")
            command = claimed["command"]
            assert command is not None
            assert command["id"] == queued["command_id"]
            assert command["action"] == "water"
            assert command["duration_ms"] == 10000

            # A claimed command is delivered once, not repeatedly.
            assert main.get_device_command(device_id="plantpal-esp32")["command"] is None

            completed = main.complete_device_command(
                queued["command_id"],
                WateringCompletion(success=True, detail="smoke test"),
            )
            assert completed["status"] == "completed"
            assert main.watering_status()["latest"]["status"] == "completed"

            # Raw ADC is retained while uncalibrated percentages remain null.
            main.receive_telemetry(Telemetry(soil_raw=2310, soil_moisture_pct=None))
            latest = main.dashboard()["latest"]
            assert latest["soil_raw"] == 2310
            assert latest["soil_moisture_pct"] is None

        finally:
            main.DB_PATH = original_db_path

    print("PlantPal hardware API smoke test: PASS")


if __name__ == "__main__":
    run()
