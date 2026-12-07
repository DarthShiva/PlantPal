"""Offline regression tests for PlantPal telemetry and manual watering APIs."""
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main
from main import Telemetry, WateringRequest, CommandAcknowledgement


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

            # Plant selection and telemetry remain functional.
            assert main.get_plants()["plants"]
            telemetry = Telemetry(device_id="plantpal-esp32", soil_raw=2310)
            accepted = main.receive_telemetry(telemetry)
            assert accepted["accepted"] is True
            assert main.dashboard()["latest"]["soil_raw"] == 2310
            assert main.dashboard()["latest"]["soil_moisture_pct"] is None

            # Watering is rejected unless a recent device telemetry exists.
            expect_http_error(
                lambda: main.request_watering(WateringRequest(device_id="offline-device")),
                409,
            )

            queued = main.request_watering(WateringRequest())
            assert queued["accepted"] is True
            assert queued["command"]["duration_seconds"] == 10
            command_id = queued["command"]["id"]

            # Duplicate active commands are rejected.
            expect_http_error(lambda: main.request_watering(WateringRequest()), 409)

            # ESP32 polls; backend marks the command dispatched.
            polled = main.get_device_command(device_id="plantpal-esp32")
            command = polled["command"]
            assert command["id"] == command_id
            assert command["status"] == "dispatched"
            assert command["duration_seconds"] == 10

            # Re-polling does not create a new command.
            assert main.get_device_command(device_id="plantpal-esp32")["command"]["id"] == command_id

            started = main.acknowledge_device_command(
                command_id,
                CommandAcknowledgement(status="started", message="pump on"),
            )
            assert started["status"] == "started"

            completed = main.acknowledge_device_command(
                command_id,
                CommandAcknowledgement(status="completed", message="local timer switched relay off"),
            )
            assert completed["status"] == "completed"
            status = main.watering_status(device_id="plantpal-esp32")
            assert status["command"]["status"] == "completed"
            assert status["device_online"] is True

            # A repeated start acknowledgement is idempotent and cannot reactivate hardware.
            repeated_start = main.acknowledge_device_command(
                command_id,
                CommandAcknowledgement(status="started"),
            )
            assert repeated_start["status"] == "completed"
        finally:
            main.DB_PATH = original_db_path

    print("PlantPal API regression tests: PASS")


if __name__ == "__main__":
    run()
