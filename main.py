from datetime import datetime, timezone, timedelta
from pathlib import Path
from threading import Lock, Timer
import json
import os
import sqlite3
import urllib.parse
import urllib.request
import webbrowser

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional, Literal

from plant_library import PLANTS, get_plant, list_plants

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "plantpal.db"
app = FastAPI(title="PlantPal", version="0.6.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
lock = Lock()

class PlantSelection(BaseModel):
    plant_id: str = Field(min_length=1, max_length=50)


class Telemetry(BaseModel):
    device_id: str = Field(default="plantpal-esp32", max_length=80)
    soil_raw: int = Field(ge=0, le=4095)
    soil_moisture_pct: Optional[float] = Field(default=None, ge=0, le=100)
    temperature_c: Optional[float] = Field(default=None, ge=-20, le=80)
    humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    sensor_ok: bool = True
    timestamp: Optional[str] = None


class WateringRequest(BaseModel):
    device_id: str = Field(default="plantpal-esp32", min_length=1, max_length=80)
    duration_seconds: int = Field(default=10, ge=10, le=10)


class CommandAcknowledgement(BaseModel):
    device_id: str = Field(default="plantpal-esp32", min_length=1, max_length=80)
    status: Literal["started", "completed", "failed"]
    message: Optional[str] = Field(default=None, max_length=200)

def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                soil_raw INTEGER NOT NULL,
                soil_moisture_pct REAL,
                temperature_c REAL,
                humidity_pct REAL,
                sensor_ok INTEGER NOT NULL DEFAULT 1,
                timestamp TEXT,
                received_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_received_at ON telemetry(received_at DESC)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS watering_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                action TEXT NOT NULL DEFAULT 'water',
                duration_seconds INTEGER NOT NULL DEFAULT 10,
                status TEXT NOT NULL DEFAULT 'queued',
                message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_watering_status ON watering_commands(status, id)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        # Set a default plant only when no selection has been saved before.
        conn.execute(
            """
            INSERT OR IGNORE INTO app_settings (setting_key, setting_value, updated_at)
            VALUES ('selected_plant', 'basil', ?)
            """,
            (datetime.now(timezone.utc).isoformat(),)
        )

@app.on_event("startup")
def startup():
    init_db()

def serialize(row):
    d = dict(row)
    d["sensor_ok"] = bool(d.get("sensor_ok", True))
    return d

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")

@app.get("/api/v1/health")
def health():
    with connect_db() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM telemetry").fetchone()["n"]
    return {"status": "ok", "history_count": count, "database": "SQLite persistent local prototype"}

@app.get("/api/v1/plants")
def get_plants():
    """Return the complete plant library for the website selector."""
    return {"plants": list_plants()}


@app.get("/api/v1/plants/{plant_id}")
def get_plant_profile(plant_id: str):
    """Return one plant's information and research reference."""
    plant = get_plant(plant_id)
    if plant is None:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant


@app.get("/api/v1/selected-plant")
def get_selected_plant():
    """Return the plant selection persisted in SQLite."""
    with connect_db() as conn:
        row = conn.execute(
            "SELECT setting_value, updated_at FROM app_settings WHERE setting_key = 'selected_plant'"
        ).fetchone()

    plant_id = row["setting_value"] if row else "basil"
    plant = get_plant(plant_id)
    if plant is None:
        plant_id = "basil"
        plant = get_plant(plant_id)

    return {
        "plant_id": plant_id,
        "updated_at": row["updated_at"] if row else None,
        "plant": plant
    }


@app.post("/api/v1/selected-plant")
def save_selected_plant(selection: PlantSelection):
    """Persist the selected plant so it survives browser/backend restarts."""
    plant = get_plant(selection.plant_id)
    if plant is None:
        raise HTTPException(status_code=400, detail="Unknown plant_id")

    updated_at = datetime.now(timezone.utc).isoformat()
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (setting_key, setting_value, updated_at)
            VALUES ('selected_plant', ?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET
                setting_value = excluded.setting_value,
                updated_at = excluded.updated_at
            """,
            (selection.plant_id, updated_at)
        )
        conn.commit()

    return {
        "saved": True,
        "plant_id": selection.plant_id,
        "updated_at": updated_at,
        "plant": plant
    }


@app.post("/api/v1/telemetry")
def receive_telemetry(data: Telemetry):
    row = data.model_dump()
    row["received_at"] = datetime.now(timezone.utc).isoformat()
    with connect_db() as conn:
        conn.execute("""
            INSERT INTO telemetry
            (device_id, soil_raw, soil_moisture_pct, temperature_c, humidity_pct, sensor_ok, timestamp, received_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (row["device_id"], row["soil_raw"], row["soil_moisture_pct"], row["temperature_c"],
              row["humidity_pct"], int(row["sensor_ok"]), row["timestamp"], row["received_at"]))
        conn.commit()
    return {"accepted": True, "latest": row}


def expire_stale_watering_commands(conn):
    """Fail commands that were never acknowledged or never completed."""
    now = datetime.now(timezone.utc)
    queued_cutoff = (now - timedelta(seconds=90)).isoformat()
    running_cutoff = (now - timedelta(seconds=35)).isoformat()
    conn.execute(
        """UPDATE watering_commands
           SET status='failed', message='Command expired before the ESP32 acknowledged it', updated_at=?
           WHERE status IN ('queued', 'dispatched') AND created_at < ?""",
        (now.isoformat(), queued_cutoff)
    )
    conn.execute(
        """UPDATE watering_commands
           SET status='failed', message='No completion acknowledgement received; check the pump and ESP32', updated_at=?
           WHERE status='started' AND updated_at < ?""",
        (now.isoformat(), running_cutoff)
    )


def command_dict(row):
    return dict(row) if row else None


@app.post("/api/v1/watering")
def request_watering(request: WateringRequest):
    """Queue one manual 10-second watering cycle for the ESP32."""
    now = datetime.now(timezone.utc)
    now_text = now.isoformat()
    with connect_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expire_stale_watering_commands(conn)

        active = conn.execute(
            """SELECT id, status FROM watering_commands
               WHERE device_id=? AND status IN ('queued', 'dispatched', 'started')
               ORDER BY id DESC LIMIT 1""",
            (request.device_id,)
        ).fetchone()
        if active:
            raise HTTPException(
                status_code=409,
                detail=f"A watering command is already {active['status']} (command #{active['id']})."
            )

        # Only enable the control when the ESP32 has recently checked in.
        cutoff = (now - timedelta(seconds=25)).isoformat()
        telemetry = conn.execute(
            """SELECT received_at FROM telemetry
               WHERE device_id=? ORDER BY id DESC LIMIT 1""",
            (request.device_id,)
        ).fetchone()
        if not telemetry or telemetry["received_at"] < cutoff:
            raise HTTPException(
                status_code=409,
                detail="ESP32 is offline. Wait until fresh sensor telemetry appears before watering."
            )

        previous = conn.execute(
            """SELECT status, updated_at FROM watering_commands
               WHERE device_id=? AND status IN ('completed', 'failed')
               ORDER BY id DESC LIMIT 1""",
            (request.device_id,)
        ).fetchone()
        if previous:
            previous_time = datetime.fromisoformat(previous["updated_at"])
            remaining = 20 - int((now - previous_time).total_seconds())
            if remaining > 0:
                raise HTTPException(
                    status_code=429,
                    detail=f"Please wait {remaining} seconds before another watering test."
                )

        cursor = conn.execute(
            """INSERT INTO watering_commands
               (device_id, action, duration_seconds, status, created_at, updated_at)
               VALUES (?, 'water', 10, 'queued', ?, ?)""",
            (request.device_id, now_text, now_text)
        )
        command_id = cursor.lastrowid
        conn.commit()

    return {
        "accepted": True,
        "command": {
            "id": command_id,
            "device_id": request.device_id,
            "action": "water",
            "duration_seconds": 10,
            "status": "queued",
            "created_at": now_text
        }
    }


@app.get("/api/v1/watering/status")
def watering_status(device_id: str = Query(default="plantpal-esp32", min_length=1, max_length=80)):
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(seconds=25)).isoformat()
    with connect_db() as conn:
        expire_stale_watering_commands(conn)
        row = conn.execute(
            "SELECT * FROM watering_commands WHERE device_id=? ORDER BY id DESC LIMIT 1",
            (device_id,)
        ).fetchone()
        telemetry = conn.execute(
            "SELECT received_at FROM telemetry WHERE device_id=? ORDER BY id DESC LIMIT 1",
            (device_id,)
        ).fetchone()
    item = command_dict(row)
    online = bool(telemetry and telemetry["received_at"] >= cutoff)
    return {
        "command": item,
        "active": bool(item and item["status"] in ("queued", "dispatched", "started")),
        "device_online": online,
        "last_seen": telemetry["received_at"] if telemetry else None
    }


@app.get("/api/v1/device/command")
def get_device_command(device_id: str = Query(default="plantpal-esp32", min_length=1, max_length=80)):
    """ESP32 polls this endpoint; a dispatched command stays available until acknowledged."""
    now_text = datetime.now(timezone.utc).isoformat()
    with connect_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expire_stale_watering_commands(conn)
        row = conn.execute(
            """SELECT * FROM watering_commands
               WHERE device_id=? AND status IN ('queued', 'dispatched', 'started')
               ORDER BY id ASC LIMIT 1""",
            (device_id,)
        ).fetchone()
        if row and row["status"] == "queued":
            conn.execute(
                "UPDATE watering_commands SET status='dispatched', updated_at=? WHERE id=?",
                (now_text, row["id"])
            )
            row = conn.execute(
                "SELECT * FROM watering_commands WHERE id=?", (row["id"],)
            ).fetchone()
        conn.commit()
    return {"command": command_dict(row)}


@app.post("/api/v1/device/command/{command_id}/ack")
def acknowledge_device_command(command_id: int, ack: CommandAcknowledgement):
    now_text = datetime.now(timezone.utc).isoformat()
    with connect_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM watering_commands WHERE id=?", (command_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Watering command not found")
        if row["device_id"] != ack.device_id:
            raise HTTPException(status_code=403, detail="Device ID does not match this command")

        current = row["status"]
        if ack.status == "started":
            if current not in ("dispatched", "started"):
                if current == "completed":
                    return {"accepted": True, "status": current, "command_id": command_id}
                raise HTTPException(status_code=409, detail=f"Cannot mark a {current} command as started")
            conn.execute(
                """UPDATE watering_commands
                   SET status='started', started_at=COALESCE(started_at, ?),
                       updated_at=?, message=? WHERE id=?""",
                (now_text, now_text, ack.message, command_id)
            )
        elif ack.status == "completed":
            if current == "completed":
                return {"accepted": True, "status": current, "command_id": command_id}
            if current != "started":
                raise HTTPException(status_code=409, detail=f"Cannot complete a {current} command")
            conn.execute(
                """UPDATE watering_commands
                   SET status='completed', completed_at=?, updated_at=?, message=? WHERE id=?""",
                (now_text, now_text, ack.message, command_id)
            )
        else:
            if current == "failed":
                return {"accepted": True, "status": current, "command_id": command_id}
            if current not in ("queued", "dispatched", "started"):
                raise HTTPException(status_code=409, detail=f"Cannot fail a {current} command")
            conn.execute(
                """UPDATE watering_commands
                   SET status='failed', updated_at=?, message=? WHERE id=?""",
                (now_text, ack.message or "ESP32 reported a watering failure", command_id)
            )
        conn.commit()

    return {"accepted": True, "status": ack.status, "command_id": command_id}


@app.get("/api/v1/dashboard")
def dashboard():
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM telemetry ORDER BY id DESC LIMIT 100").fetchall()
    data = [serialize(r) for r in rows]
    return {"latest": data[0] if data else None, "history": data}

@app.get("/api/v1/history")
def get_history(limit: int = Query(default=20, ge=1, le=100)):
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM telemetry ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return {"history": [serialize(r) for r in rows]}

@app.get("/api/v1/weather")
def weather(latitude: float = Query(ge=-90, le=90), longitude: float = Query(ge=-180, le=180)):
    # Open-Meteo requires no API key for this prototype. Fetch is server-side.
    params = urllib.parse.urlencode({
        "latitude": latitude, "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto", "forecast_days": 1
    })
    url = "https://api.open-meteo.com/v1/forecast?" + params
    req = urllib.request.Request(url, headers={"User-Agent": "PlantPal/0.4"})
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        current = payload.get("current", {})
        daily = payload.get("daily", {})
        code = current.get("weather_code")
        descriptions = {
            0:"Clear sky",1:"Mainly clear",2:"Partly cloudy",3:"Overcast",
            45:"Fog",48:"Depositing rime fog",51:"Light drizzle",53:"Drizzle",
            55:"Dense drizzle",61:"Slight rain",63:"Moderate rain",65:"Heavy rain",
            71:"Slight snow",73:"Moderate snow",75:"Heavy snow",80:"Rain showers",
            81:"Moderate rain showers",82:"Heavy rain showers",95:"Thunderstorm",
            96:"Thunderstorm with hail",99:"Thunderstorm with heavy hail"
        }
        return {
            "provider": "Open-Meteo",
            "temperature_c": current.get("temperature_2m"),
            "apparent_temperature_c": current.get("apparent_temperature"),
            "humidity_pct": current.get("relative_humidity_2m"),
            "precipitation_mm": current.get("precipitation"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "weather_code": code,
            "conditions": descriptions.get(code, "Current conditions"),
            "daily_max_c": (daily.get("temperature_2m_max") or [None])[0],
            "daily_min_c": (daily.get("temperature_2m_min") or [None])[0],
            "rain_probability_pct": (daily.get("precipitation_probability_max") or [None])[0],
            "timezone": payload.get("timezone"),
            "fetched_at": datetime.now(timezone.utc).isoformat()
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Weather service unavailable. Check internet and try again.") from exc

if __name__ == "__main__":
    import uvicorn
    Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:8002")).start()
    uvicorn.run(app, host="0.0.0.0", port=8002)
