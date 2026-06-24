import random
import polyline
import os
import requests
import math
from . import db_manager, mock_maps

# Geofence boundary for SF SoMa / Financial District
LAT_MIN, LAT_MAX = 37.770, 37.795
LNG_MIN, LNG_MAX = -122.415, -122.390

SIMULATION_MODE = os.getenv("SIMULATION_MODE", "local").lower()
MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")

# Perform validation check for live mode
if SIMULATION_MODE == "live" and not MAPS_API_KEY:
    print("\n" + "!" * 80)
    print("  [WARNING] SIMULATION_MODE is set to 'live' but GOOGLE_MAPS_API_KEY is missing!")
    print("  [WARNING] Automatically falling back to 'local' mode (offline mock maps).")
    print("!" * 80 + "\n")
    SIMULATION_MODE = "local"

USE_MOCK_MAPS = (SIMULATION_MODE != "live")

def get_maps_route(origin, destination, avoid_points=None):
    """
    Fetches route from Google Maps or local mock router.
    """
    if USE_MOCK_MAPS:
        return mock_maps.generate_grid_route(origin, destination, avoid_points)
        
    # Real Google Maps directions API call
    # Note: official directions API can't avoid arbitrary polylines directly, 
    # but we can simulate avoidance by asking for alternative routes and picking 
    # the one that doesn't intersect the avoid_points.
    url = f"https://maps.googleapis.com/maps/api/directions/json"
    params = {
        "origin": f"{origin[0]},{origin[1]}",
        "destination": f"{destination[0]},{destination[1]}",
        "key": MAPS_API_KEY,
        "alternatives": "true"
    }
    
    try:
        response = requests.get(url, params=params)
        data = response.json()
        if response.status_code == 200 and data.get("status") == "OK":
            # If we need to avoid specific points, inspect alternative routes
            if avoid_points and len(data["routes"]) > 1:
                for route in data["routes"]:
                    poly_points = polyline.decode(route["overview_polyline"]["points"])
                    intersects = False
                    for pt in poly_points:
                        for avoid in avoid_points:
                            # Distance check (~100m)
                            lat_mid = (pt[0] + avoid[0]) / 2.0
                            lat_dist = abs(pt[0] - avoid[0]) * 111000
                            lng_dist = abs(pt[1] - avoid[1]) * 111000 * math.cos(math.radians(lat_mid))
                            if (lat_dist + lng_dist) < 120:
                                intersects = True
                                break
                        if intersects:
                            break
                    if not intersects:
                        return {"routes": [route]} # Return this non-intersecting route
            return data
    except Exception as e:
        print(f"Error fetching Google Maps route: {e}. Falling back to mock maps.")
        
    return mock_maps.generate_grid_route(origin, destination, avoid_points)

def generate_random_point():
    lat = random.uniform(LAT_MIN, LAT_MAX)
    lng = random.uniform(LNG_MIN, LNG_MAX)
    return (lat, lng)

def setup_simulation_fleet(num_civilians=10):
    """
    Wipes the database and populates it with 1 EMS vehicle and N civilian vehicles.
    EMS vehicle starts at T=10 seconds.
    Civilians start at various times T=[0, 30] seconds.
    """
    db_manager.clear_db()
    db_manager.init_db()
    
    # 1. Generate EMS Trip
    # EMS traverses across the diagonal from bottom-left to top-right
    ems_origin = (37.772, -122.412)
    ems_destination = (37.792, -122.392)
    ems_route_data = get_maps_route(ems_origin, ems_destination)
    ems_polyline = ems_route_data["routes"][0]["overview_polyline"]["points"]
    ems_duration = ems_route_data["routes"][0]["legs"][0]["duration"]["value"]
    
    db_manager.insert_trip(
        trip_id="EMS_UNIT_1",
        vehicle_type="EMS",
        origin=f"{ems_origin[0]},{ems_origin[1]}",
        destination=f"{ems_destination[0]},{ems_destination[1]}",
        polyline=ems_polyline,
        status="active",
        start_time=10.0, # starts at T=10 seconds
        eta=ems_duration
    )
    
    # Extract EMS route coordinates for conflict generation
    ems_points = polyline.decode(ems_polyline)
    
    # 2. Generate Civilian Trips
    # To ensure there are spatial-temporal conflicts, we force a few civilians 
    # to intersect the EMS route.
    for i in range(num_civilians):
        civ_id = f"CIVILIAN_{i+1}"
        start_time = random.uniform(0.0, 20.0) # stagger start times
        
        # Stagger routes: half of the civilians are randomly placed,
        # the other half are forced to cross the EMS route.
        if i % 2 == 0:
            # Random trip
            origin = generate_random_point()
            destination = generate_random_point()
        else:
            # Intersecting trip: pick a point on the EMS route, use it as a midpoint
            mid_pt = random.choice(ems_points[3:-3]) # avoid start/end
            # Generate perpendicular-like origin/destination around mid_pt
            origin = (mid_pt[0] + random.uniform(-0.008, 0.008), mid_pt[1] + random.uniform(-0.008, 0.008))
            destination = (mid_pt[0] + random.uniform(-0.008, 0.008), mid_pt[1] + random.uniform(-0.008, 0.008))
            
        civ_route_data = get_maps_route(origin, destination)
        civ_polyline = civ_route_data["routes"][0]["overview_polyline"]["points"]
        civ_duration = civ_route_data["routes"][0]["legs"][0]["duration"]["value"]
        
        db_manager.insert_trip(
            trip_id=civ_id,
            vehicle_type="Civilian",
            origin=f"{origin[0]},{origin[1]}",
            destination=f"{destination[0]},{destination[1]}",
            polyline=civ_polyline,
            status="active",
            start_time=start_time,
            eta=civ_duration
        )
        
    print(f"Scaffolded simulation fleet: 1 EMS unit, {num_civilians} civilian units.")

def get_polyline_coordinate(polyline_str, progress):
    """
    Decodes the polyline and returns the interpolated coordinate corresponding to progress [0, 1].
    """
    coords = polyline.decode(polyline_str)
    if not coords:
        return (0.0, 0.0)
    
    if progress <= 0:
        return coords[0]
    if progress >= 1:
        return coords[-1]
        
    # Calculate cumulative distance along segments
    dists = []
    total_dist = 0.0
    for i in range(len(coords) - 1):
        p1 = coords[i]
        p2 = coords[i+1]
        # Approximation of distance
        d = math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
        dists.append(d)
        total_dist += d
        
    if total_dist == 0:
        return coords[0]
        
    target_dist = progress * total_dist
    current_dist = 0.0
    
    for i, d in enumerate(dists):
        if current_dist + d >= target_dist:
            # Interpolate on this segment
            seg_progress = (target_dist - current_dist) / d
            lat = coords[i][0] + seg_progress * (coords[i+1][0] - coords[i][0])
            lng = coords[i][1] + seg_progress * (coords[i+1][1] - coords[i][1])
            return (lat, lng)
        current_dist += d
        
    return coords[-1]
