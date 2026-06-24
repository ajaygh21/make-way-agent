import polyline
import math
from shapely.geometry import LineString, Point
from . import db_manager, ems_generator

def get_distance_meters(p1, p2):
    lat_mid = (p1[0] + p2[0]) / 2.0
    lat_dist = abs(p1[0] - p2[0]) * 111000
    lng_dist = abs(p1[1] - p2[1]) * 111000 * math.cos(math.radians(lat_mid))
    return math.sqrt(lat_dist**2 + lng_dist**2)

def detect_conflicts(current_time):
    """
    Scans active trips in the SQLite database and returns a list of detected
    spatial-temporal conflicts between the EMS unit and civilian vehicles.
    
    A conflict is defined as:
    1. The civilian's remaining path intersects a 100m buffer of the EMS path.
    2. They are predicted to reach the intersection point within 180 seconds of each other.
    """
    trips = db_manager.get_active_trips()
    ems_trip = next((t for t in trips if t["vehicle_type"] == "EMS"), None)
    if not ems_trip:
        return []
        
    civilian_trips = [t for t in trips if t["vehicle_type"] == "Civilian"]
    
    # Calculate EMS progress
    ems_elapsed = current_time - ems_trip["start_time"]
    if ems_elapsed < 0:
        return [] # EMS has not departed yet
        
    ems_progress = ems_elapsed / ems_trip["eta"]
    if ems_progress >= 1.0:
        return [] # EMS has finished
        
    ems_points = polyline.decode(ems_trip["polyline"])
    # Slice the ems points to keep only the remaining path
    ems_remaining_idx = int(ems_progress * len(ems_points))
    ems_remaining_pts = ems_points[ems_remaining_idx:]
    if len(ems_remaining_pts) < 2:
        return []
        
    ems_line = LineString(ems_remaining_pts)
    # 100m buffer in degrees (~0.0009 degrees is roughly 100m)
    ems_buffer = ems_line.buffer(0.0009)
    
    detected_conflicts = []
    
    for civ in civilian_trips:
        civ_elapsed = current_time - civ["start_time"]
        if civ_elapsed < 0:
            continue # not started yet
            
        civ_progress = civ_elapsed / civ["eta"]
        if civ_progress >= 1.0:
            continue # completed
            
        civ_points = polyline.decode(civ["polyline"])
        civ_remaining_idx = int(civ_progress * len(civ_points))
        civ_remaining_pts = civ_points[civ_remaining_idx:]
        if len(civ_remaining_pts) < 2:
            continue
            
        civ_line = LineString(civ_remaining_pts)
        
        # 1. Spatial Check: Does civilian's remaining path intersect the EMS buffer?
        if civ_line.intersects(ems_buffer):
            # Find the intersection geometry
            intersection = civ_line.intersection(ems_buffer)
            # Find the first point of intersection
            if not intersection.is_empty:
                # Get the intersection point (approximate with the centroid or representative point)
                intersect_pt = intersection.centroid
                intersect_coord = (intersect_pt.x, intersect_pt.y) # (lat, lng) because in LineString x=lat and y=lng
                
                # 2. Temporal Check: When do they reach the intersection?
                # Calculate distance from current position to intersection point for both EMS and civilian
                
                # EMS distance to intersection
                ems_current_loc = ems_generator.get_polyline_coordinate(ems_trip["polyline"], ems_progress)
                # find index of closest point to current location
                ems_to_intersect_dist = get_distance_meters(ems_current_loc, intersect_coord)
                # Projected time for EMS to reach intersection (assuming constant speed along route)
                # Speed = total_distance / eta
                ems_points_full = polyline.decode(ems_trip["polyline"])
                ems_total_dist = sum(get_distance_meters(ems_points_full[j], ems_points_full[j+1]) for j in range(len(ems_points_full)-1))
                ems_speed = ems_total_dist / ems_trip["eta"] if ems_trip["eta"] > 0 else 11.0
                ems_time_to_intersect = ems_to_intersect_dist / ems_speed
                
                # Civilian distance to intersection
                civ_current_loc = ems_generator.get_polyline_coordinate(civ["polyline"], civ_progress)
                civ_to_intersect_dist = get_distance_meters(civ_current_loc, intersect_coord)
                civ_points_full = polyline.decode(civ["polyline"])
                civ_total_dist = sum(get_distance_meters(civ_points_full[j], civ_points_full[j+1]) for j in range(len(civ_points_full)-1))
                civ_speed = civ_total_dist / civ["eta"] if civ["eta"] > 0 else 11.0
                civ_time_to_intersect = civ_to_intersect_dist / civ_speed
                
                # Time difference between their arrivals
                time_diff = abs(ems_time_to_intersect - civ_time_to_intersect)
                
                # If they arrive within 180 seconds (3 mins) of each other, it's a conflict!
                if time_diff < 180:
                    incident_id = f"INCIDENT_{ems_trip['trip_id']}_{civ['trip_id']}"
                    
                    conflict_info = {
                        "incident_id": incident_id,
                        "ems_trip_id": ems_trip["trip_id"],
                        "civilian_trip_id": civ["trip_id"],
                        "conflict_latitude": intersect_coord[0],
                        "conflict_longitude": intersect_coord[1],
                        "ems_time_to_intersect": ems_time_to_intersect,
                        "civ_time_to_intersect": civ_time_to_intersect,
                        "time_difference": time_diff,
                        "current_time": current_time
                    }
                    
                    detected_conflicts.append(conflict_info)
                    
                    # Log the incident in the database
                    db_manager.log_incident(
                        incident_id=incident_id,
                        ems_trip_id=ems_trip["trip_id"],
                        civilian_trip_id=civ["trip_id"],
                        lat=intersect_coord[0],
                        lng=intersect_coord[1],
                        timestamp=current_time,
                        status="detected"
                    )
                    
    return detected_conflicts
