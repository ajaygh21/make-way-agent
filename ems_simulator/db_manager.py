import sqlite3
import os

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "active_trips.db"))

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Trips table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trips (
            trip_id TEXT PRIMARY KEY,
            vehicle_type TEXT NOT NULL, -- 'EMS' or 'Civilian'
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            polyline TEXT NOT NULL,
            original_polyline TEXT NOT NULL,
            status TEXT NOT NULL, -- 'active', 'rerouted', 'completed'
            start_time REAL NOT NULL,
            eta REAL NOT NULL
        )
    """)
    
    # 2. Telemetry table (tracks individual vehicle coordinates over time)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id TEXT NOT NULL,
            timestamp REAL NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            speed REAL NOT NULL,
            FOREIGN KEY (trip_id) REFERENCES trips (trip_id)
        )
    """)
    
    # 3. Incidents table (tracks conflicts detected between EMS and Civilians)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            ems_trip_id TEXT NOT NULL,
            civilian_trip_id TEXT NOT NULL,
            conflict_latitude REAL NOT NULL,
            conflict_longitude REAL NOT NULL,
            detection_time REAL NOT NULL,
            status TEXT NOT NULL, -- 'detected', 'rerouted', 'ignored'
            FOREIGN KEY (ems_trip_id) REFERENCES trips (trip_id),
            FOREIGN KEY (civilian_trip_id) REFERENCES trips (trip_id)
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")

def clear_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS telemetry")
    cursor.execute("DROP TABLE IF EXISTS incidents")
    cursor.execute("DROP TABLE IF EXISTS trips")
    conn.commit()
    conn.close()

def insert_trip(trip_id, vehicle_type, origin, destination, polyline, status, start_time, eta):
    conn = get_db_connection()
    cursor = conn.cursor()
    # If the trip already exists, we preserve its original_polyline
    cursor.execute("SELECT original_polyline FROM trips WHERE trip_id = ?", (trip_id,))
    row = cursor.fetchone()
    original_poly = row[0] if row else polyline
    
    # Enforce minimum ETA of 5.0s to prevent division by zero in simulator progress
    safe_eta = max(5.0, float(eta))
    
    cursor.execute("""
        INSERT OR REPLACE INTO trips (trip_id, vehicle_type, origin, destination, polyline, original_polyline, status, start_time, eta)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (trip_id, vehicle_type, origin, destination, polyline, original_poly, status, start_time, safe_eta))
    conn.commit()
    conn.close()

def mark_trip_completed(trip_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE trips SET status = 'completed' WHERE trip_id = ?
    """, (trip_id,))
    conn.commit()
    conn.close()

def update_trip_polyline(trip_id, new_polyline, new_eta=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if new_eta is not None:
        safe_eta = max(5.0, float(new_eta))
        cursor.execute("""
            UPDATE trips SET polyline = ?, eta = ?, status = 'rerouted' WHERE trip_id = ?
        """, (new_polyline, safe_eta, trip_id))
    else:
        cursor.execute("""
            UPDATE trips SET polyline = ?, status = 'rerouted' WHERE trip_id = ?
        """, (new_polyline, trip_id))
    conn.commit()
    conn.close()

def log_telemetry(trip_id, timestamp, latitude, longitude, speed):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO telemetry (trip_id, timestamp, latitude, longitude, speed)
        VALUES (?, ?, ?, ?, ?)
    """, (trip_id, timestamp, latitude, longitude, speed))
    conn.commit()
    conn.close()

def log_incident(incident_id, ems_trip_id, civilian_trip_id, lat, lng, timestamp, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO incidents (incident_id, ems_trip_id, civilian_trip_id, conflict_latitude, conflict_longitude, detection_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (incident_id, ems_trip_id, civilian_trip_id, lat, lng, timestamp, status))
    conn.commit()
    conn.close()

def update_incident_status(incident_id, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE incidents SET status = ? WHERE incident_id = ?
    """, (status, incident_id))
    conn.commit()
    conn.close()

def get_active_trips():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM trips WHERE status IN ('active', 'rerouted')")
    trips = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return trips
