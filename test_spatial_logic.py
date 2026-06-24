import sqlite3
import polyline
import sys
import os

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from ems_simulator import db_manager, ems_generator
from shapely.geometry import LineString

def test():
    conn = db_manager.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM trips")
    trips = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    print("Total trips in DB:", len(trips))
    ems_trip = next((t for t in trips if t["vehicle_type"] == "EMS"), None)
    if not ems_trip:
        print("No EMS trip found in DB. Please run setup first.")
        return
        
    ems_pts = polyline.decode(ems_trip["polyline"])
    print(f"EMS Route: {len(ems_pts)} points. Start point: {ems_pts[0]}, End point: {ems_pts[-1]}")
    
    civilians = [t for t in trips if t["vehicle_type"] == "Civilian"]
    ems_line = LineString(ems_pts)
    ems_buffer = ems_line.buffer(0.0009)
    
    for civ in civilians:
        civ_pts = polyline.decode(civ["polyline"])
        civ_line = LineString(civ_pts)
        intersects = civ_line.intersects(ems_buffer)
        print(f"Civilian {civ['trip_id']}: Start {civ_pts[0]}, End {civ_pts[-1]} | Intersects EMS buffer (full route)? {intersects}")
        
        if intersects:
            intersection = civ_line.intersection(ems_buffer)
            print(f"  Intersection: {intersection.centroid.y}, {intersection.centroid.x}")

if __name__ == "__main__":
    # If the DB is empty, scaffold it first
    conn = db_manager.get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT count(*) FROM trips")
        count = cursor.fetchone()[0]
    except Exception:
        count = 0
    conn.close()
    
    if count == 0:
        print("DB is empty. Scaffolding first...")
        ems_generator.setup_simulation_fleet(num_civilians=10)
        
    test()
