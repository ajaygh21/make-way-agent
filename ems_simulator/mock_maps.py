import polyline
import math
import numpy as np

# SF Bounding Box parameters
LAT_MIN, LAT_MAX = 37.770, 37.795
LNG_MIN, LNG_MAX = -122.415, -122.390

def get_manhattan_distance_meters(p1, p2):
    # L1 distance converted to meters roughly:
    # 1 degree latitude ~= 111,000 meters
    # 1 degree longitude ~= 111,000 * cos(lat) meters
    lat_mid = (p1[0] + p2[0]) / 2.0
    lat_dist = abs(p1[0] - p2[0]) * 111000
    lng_dist = abs(p1[1] - p2[1]) * 111000 * math.cos(math.radians(lat_mid))
    return lat_dist + lng_dist

def generate_grid_route(origin, destination, avoid_route_points=None):
    """
    Generates a Manhattan grid route between origin (lat, lng) and destination (lat, lng).
    If avoid_route_points is provided and intersects the standard path (lat1 -> lat2 -> lng2),
    it generates an alternative path (lat1 -> lng2 -> lat2) or inserts a detour block.
    """
    p1 = (float(origin[0]), float(origin[1]))
    p2 = (float(destination[0]), float(destination[1]))
    
    # We can choose two main paths on a grid:
    # Path A: Vertically then Horizontally (lat1,lng1) -> (lat2,lng1) -> (lat2,lng2)
    # Path B: Horizontally then Vertically (lat1,lng1) -> (lat1,lng2) -> (lat2,lng2)
    
    def get_path_coords(primary_path_type="A"):
        coords = []
        num_steps = 15 # number of coordinate ticks for smooth simulation
        
        if primary_path_type == "A":
            # (lat1, lng1) -> (lat2, lng1)
            lats = np.linspace(p1[0], p2[0], num_steps)
            for lat in lats:
                coords.append((lat, p1[1]))
            # (lat2, lng1) -> (lat2, lng2)
            lngs = np.linspace(p1[1], p2[1], num_steps)
            for lng in lngs[1:]: # skip duplicate midpoint
                coords.append((p2[0], lng))
        else:
            # (lat1, lng1) -> (lat1, lng2)
            lngs = np.linspace(p1[1], p2[1], num_steps)
            for lng in lngs:
                coords.append((p1[0], lng))
            # (lat1, lng2) -> (lat2, lng2)
            lats = np.linspace(p1[0], p2[0], num_steps)
            for lat in lats[1:]:
                coords.append((lat, p2[1]))
                
        return coords

    path_coords = get_path_coords("A")
    
    # Check if Path A intersects any avoid points
    if avoid_route_points:
        # A simple check: if any of the coordinates in Path A is very close to avoid points
        intersects = False
        for pt_a in path_coords:
            for pt_avoid in avoid_route_points:
                # 100 meters threshold
                if get_manhattan_distance_meters(pt_a, pt_avoid) < 120:
                    intersects = True
                    break
            if intersects:
                break
        
        # If it intersects, swap to Path B
        if intersects:
            path_coords = get_path_coords("B")
            
            # If Path B also intersects, add an extra block detour (e.g. offset the latitude by a bit)
            intersects_b = False
            for pt_b in path_coords:
                for pt_avoid in avoid_route_points:
                    if get_manhattan_distance_meters(pt_b, pt_avoid) < 120:
                        intersects_b = True
                        break
                if intersects_b:
                    break
            
            if intersects_b:
                # Double detour: offset the longitude of intermediate path by 0.003 (~300m)
                coords = []
                offset = 0.003 if p1[1] < LNG_MAX - 0.003 else -0.003
                # Go to detour point first
                detour_p = (p1[0], p1[1] + offset)
                lats = np.linspace(p1[0], p2[0], 10)
                for lat in lats:
                    coords.append((lat, p1[1] + offset))
                # Then go to destination
                lngs = np.linspace(p1[1] + offset, p2[1], 10)
                for lng in lngs[1:]:
                    coords.append((p2[0], lng))
                path_coords = coords

    # Calculate distance
    total_dist = 0.0
    for i in range(len(path_coords) - 1):
        total_dist += get_manhattan_distance_meters(path_coords[i], path_coords[i+1])
        
    # Baseline speed: 11 meters/second (~40 km/h or 25 mph)
    speed = 11.0
    duration = total_dist / speed
    
    # Encode the polyline
    encoded_polyline = polyline.encode(path_coords)
    
    return {
        "routes": [
            {
                "legs": [
                    {
                        "distance": {"value": int(total_dist), "text": f"{total_dist/1000:.2f} km"},
                        "duration": {"value": int(duration), "text": f"{duration/60:.1f} mins"},
                        "steps": [
                            {
                                "start_location": {"lat": pt[0], "lng": pt[1]},
                                "end_location": {"lat": path_coords[idx+1][0], "lng": path_coords[idx+1][1]}
                            } for idx, pt in enumerate(path_coords[:-1])
                        ],
                        "end_location": {"lat": p2[0], "lng": p2[1]},
                        "start_location": {"lat": p1[0], "lng": p1[1]}
                    }
                ],
                "overview_polyline": {"points": encoded_polyline}
            }
        ]
    }
