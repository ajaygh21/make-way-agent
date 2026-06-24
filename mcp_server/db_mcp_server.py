import sys
import os
from mcp.server.fastmcp import FastMCP

# Ensure the parent directory is in path so we can import ems_simulator modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ems_simulator import db_manager, ems_generator

mcp = FastMCP("MakeWayDatabaseServer")

@mcp.tool()
def get_active_civilian_trips() -> str:
    """
    Retrieves all civilian vehicle trips currently active in the geofence.
    Returns a string summary containing trip ID, origin, destination, current status,
    and polyline coordinates.
    """
    trips = db_manager.get_active_trips()
    civilian_trips = [t for t in trips if t["vehicle_type"] == "Civilian"]
    
    if not civilian_trips:
        return "No active civilian trips found."
        
    result = []
    for t in civilian_trips:
        result.append(
            f"Trip ID: {t['trip_id']}\n"
            f"  Origin: {t['origin']}\n"
            f"  Destination: {t['destination']}\n"
            f"  Status: {t['status']}\n"
            f"  ETA: {t['eta']} seconds\n"
        )
    return "\n".join(result)

@mcp.tool()
def mark_civilian_rerouted(trip_id: str, current_lat: float, current_lng: float, avoid_polyline: str) -> str:
    """
    Calculates a new route for a civilian vehicle starting from its current position
    to its original destination, explicitly avoiding the EMS route polyline.
    Updates the database with the new polyline and status.
    """
    # 1. Get original trip details
    conn = db_manager.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id,))
    trip = cursor.fetchone()
    conn.close()
    
    if not trip:
        return f"Error: Trip ID {trip_id} not found."
        
    destination_str = trip["destination"]
    dest_lat, dest_lng = map(float, destination_str.split(","))
    
    # Decodes avoid_polyline to get coordinate points
    import polyline
    avoid_points = polyline.decode(avoid_polyline)
    
    # 2. Call maps router with avoid coordinates
    current_loc = (current_lat, current_lng)
    dest_loc = (dest_lat, dest_lng)
    
    # Use ems_generator.get_maps_route which toggles mock/live maps automatically
    new_route_data = ems_generator.get_maps_route(current_loc, dest_loc, avoid_points)
    new_polyline = new_route_data["routes"][0]["overview_polyline"]["points"]
    new_duration = new_route_data["routes"][0]["legs"][0]["duration"]["value"]
    
    # 3. Update in database
    db_manager.update_trip_polyline(trip_id, new_polyline, new_duration)
    
    return (
        f"Successfully rerouted civilian unit {trip_id}.\n"
        f"  New ETA: {new_duration} seconds\n"
        f"  Status updated to: rerouted"
    )

@mcp.tool()
def update_civilian_route(trip_id: str, polyline: str, eta_seconds: float) -> str:
    """
    Directly updates the route polyline and ETA for a civilian vehicle in the database,
    marking its status as 'rerouted'.
    """
    db_manager.update_trip_polyline(trip_id, polyline, eta_seconds)
    return f"Successfully updated route for civilian vehicle {trip_id} in the database."

@mcp.tool()
def log_conflict_resolution(incident_id: str, status: str) -> str:
    """
    Updates the resolution status of a detected incident (conflict zone) in the database.
    Status can be 'rerouted' (successfully avoided) or 'ignored' (could not be avoided).
    """
    db_manager.update_incident_status(incident_id, status)
    return f"Incident {incident_id} resolution status updated to: {status}"

if __name__ == "__main__":
    mcp.run()
