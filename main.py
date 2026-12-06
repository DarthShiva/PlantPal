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
from typing import Optional

from plant_library import PLANTS, get_plant, list_plants

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "plantpal.db"
app = FastAPI(title="PlantPal", version="0.6.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
lock = Lock()

class PlantSelection(BaseModel):
    plant_id: str = Field(min_length=1, max_length=50)


class WateringCompletion(BaseModel):
    success: bool
    detail: Optional[str] = Field(default=None, max_length=200)


class Telemetry(BaseModel):
    device_id: str = Field(default="plantpal-esp32", max_length=80)
    soil_raw: int = Field(ge=0, le=4095)
    soil_moisture_pct: Optional[float] = Field(default=None, ge=0, le=100)
    temperature_c: Optional[float] = Field(default=None, ge=-20, le=80)
    humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    sensor_ok: bool = True
    timestamp: Optional[str] = None

def expire_stale_commands(conn):
    """Release commands that the device did not claim/finish in the expected window."""
    now = datetime.now(timezone.utc)
    conn.execute("""
        UPDATE device_commands
        SET status='failed', completed_at=?, detail='ESP32 did not claim command within 20 seconds'
        WHERE status='pending' AND created_at < ?
    """, (now.isoformat(), (now - timedelta(seconds=20)).isoformat()))
    conn.execute("""
        UPDATE device_commands
        SET status='failed', completed_at=?, detail='ESP32 did not acknowledge completion within 30 seconds'
        WHERE status='running' AND claimed_at < ?
    """, (now.isoformat(), (now - timedelta(seconds=30)).isoformat()))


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
            CREATE TABLE IF NOT EXISTS device_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                command TEXT NOT NULL,
                duration_ms INTEGER NOT NULL DEFAULT 10000,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                claimed_at TEXT,
                completed_at TEXT,
                detail TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_device_commands_status ON device_commands(device_id, status, id)")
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

@app.post("/api/v1/watering/command")
def queue_watering_command():
    """Queue one fixed 10-second manual watering request."""
    now = datetime.now(timezone.utc)
    now_text = now.isoformat()
    with lock, connect_db() as conn:
        expire_stale_commands(conn)
        active = conn.execute("""
            SELECT id, status FROM device_commands
            WHERE device_id='plantpal-esp32' AND status IN ('pending','running')
            ORDER BY id DESC LIMIT 1
        """).fetchone()
        if active:
            raise HTTPException(status_code=409, detail=f"Watering command {active['id']} is already {active['status']}")
        recent = conn.execute("""
            SELECT created_at FROM device_commands
            WHERE device_id='plantpal-esp32' ORDER BY id DESC LIMIT 1
        """).fetchone()
        if recent and (now - datetime.fromisoformat(recent["created_at"])).total_seconds() < 60:
            raise HTTPException(status_code=429, detail="Please wait before requesting another watering cycle")
        cur = conn.execute("""
            INSERT INTO device_commands (device_id, command, duration_ms, status, created_at)
            VALUES ('plantpal-esp32', 'water', 10000, 'pending', ?)
        """, (now_text,))
        command_id = cur.lastrowid
        conn.commit()
    return {"queued": True, "command_id": command_id, "duration_ms": 10000, "status": "pending"}


@app.get("/api/v1/device/command")
def get_device_command(device_id: str = Query(default="plantpal-esp32", max_length=80)):
    """Claim the next pending command once for the device."""
    with lock, connect_db() as conn:
        row = conn.execute("""
            SELECT id, command, duration_ms FROM device_commands
            WHERE device_id=? AND status='pending' ORDER BY id ASC LIMIT 1
        """, (device_id,)).fetchone()
        if row is None:
            return {"command": None}
        claimed_at = datetime.now(timezone.utc).isoformat()
        conn.execute("UPDATE device_commands SET status='running', claimed_at=? WHERE id=? AND status='pending'",
                     (claimed_at, row["id"]))
        conn.commit()
    return {"command": {"id": row["id"], "action": row["command"], "duration_ms": row["duration_ms"]}}


@app.post("/api/v1/device/command/{command_id}/complete")
def complete_device_command(command_id: int, result: WateringCompletion):
    completed_at = datetime.now(timezone.utc).isoformat()
    status = "completed" if result.success else "failed"
    with connect_db() as conn:
        cur = conn.execute("""
            UPDATE device_commands SET status=?, completed_at=?, detail=?
            WHERE id=? AND status='running'
        """, (status, completed_at, result.detail, command_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Active command not found")
        conn.commit()
    return {"recorded": True, "command_id": command_id, "status": status}


@app.get("/api/v1/watering/status")
def watering_status():
    with connect_db() as conn:
        expire_stale_commands(conn)
        conn.commit()
        row = conn.execute("""
            SELECT id, status, created_at, completed_at, detail, duration_ms
            FROM device_commands WHERE device_id='plantpal-esp32'
            ORDER BY id DESC LIMIT 1
        """).fetchone()
    return {"latest": dict(row) if row else None}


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
