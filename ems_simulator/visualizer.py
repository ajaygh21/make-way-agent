import sqlite3
import polyline
import matplotlib.pyplot as plt
import os
import numpy as np
from shapely.geometry import LineString

# Connect to database path resolved relative to this script
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "active_trips.db"))

def generate_three_panel_plot():
    """
    Reads trajectories and incidents from active_trips.db and renders a premium
    3-panel Matplotlib plot comparing the Initial, Conflict, and Resolved States.
    """
    if not os.path.exists(DB_PATH):
        print(f"Error: Database file not found at {DB_PATH}. Cannot generate visualizer plot.")
        return
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Fetch all trips
    cursor.execute("SELECT trip_id, vehicle_type, polyline, original_polyline, status FROM trips")
    trips = cursor.fetchall()
    
    # 2. Fetch all incidents
    cursor.execute("SELECT civilian_trip_id, conflict_latitude, conflict_longitude FROM incidents")
    incidents = cursor.fetchall()
    
    # We will close the connection later after plotting Panel 3
    
    if not trips:
        print("No trips found in database. Cannot generate plot.")
        return

    # Set up dark theme layout
    plt.style.use('dark_background')
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6), dpi=150)
    fig.patch.set_facecolor('#0f0f15')
    
    c_ems = '#ff4d4d'     # Neon Red
    c_civ = '#8c8c9e'     # Slate Grey
    c_reroute = '#39ff14' # Neon Green
    c_conflict = '#ffaa00'# Warning Amber
    c_bg = '#141421'
    
    for ax in [ax1, ax2, ax3]:
        ax.set_facecolor(c_bg)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_alpha(0.3)
        ax.spines['bottom'].set_alpha(0.3)
        ax.tick_params(colors='#8c8c9e', labelsize=8)
        ax.set_xlabel('Longitude', fontsize=9, color='#8c8c9e')
        ax.set_ylabel('Latitude', fontsize=9, color='#8c8c9e')

    # Parse EMS details
    ems_trip = next((t for t in trips if t[1] == 'EMS'), None)
    civ_trips = [t for t in trips if t[1] == 'Civilian']
    
    if not ems_trip:
        print("EMS trip not found in DB.")
        return
        
    ems_original_pts = polyline.decode(ems_trip[3])
    ems_original_lats, ems_original_lngs = zip(*ems_original_pts)
    
    # --- PANEL 1: PLANNED ROUTES (INITIAL STATE) ---
    ax1.set_title('1. Planned Routes (Initial State)', fontsize=12, fontweight='bold', pad=12, color='#ffffff')
    # Plot EMS initial route
    ax1.plot(ems_original_lngs, ems_original_lats, color=c_ems, linewidth=3, label='EMS Planned Route')
    # Plot Civilian initial routes
    for civ in civ_trips:
        civ_pts = polyline.decode(civ[3]) # original_polyline
        lats, lngs = zip(*civ_pts)
        ax1.plot(lngs, lats, color=c_civ, linewidth=1.5, alpha=0.7)
    # Mark EMS start and end
    ax1.scatter(ems_original_lngs[0], ems_original_lats[0], color='#ffffff', marker='o', s=40, zorder=5)
    ax1.scatter(ems_original_lngs[-1], ems_original_lats[-1], color=c_ems, marker='*', s=80, zorder=5)
    ax1.legend(loc='lower left', fontsize=8, framealpha=0.1)

    # --- PANEL 2: CONFLICT HOTSPOTS DETECTED ---
    ax2.set_title('2. Conflict Hotspots Detected', fontsize=12, fontweight='bold', pad=12, color='#ffffff')
    # Draw EMS buffer zone (visualized by plotting lines with thick semi-transparent buffer width)
    ax2.plot(ems_original_lngs, ems_original_lats, color=c_ems, linewidth=15, alpha=0.15, label='100m Corridor Buffer')
    ax2.plot(ems_original_lngs, ems_original_lats, color=c_ems, linewidth=2)
    
    # Plot civilian paths
    for civ in civ_trips:
        civ_pts = polyline.decode(civ[3])
        lats, lngs = zip(*civ_pts)
        ax2.plot(lngs, lats, color=c_civ, linewidth=1.5, alpha=0.5)
        
    # Plot conflict markers
    if incidents:
        inc_lngs, inc_lats = [], []
        for inc in incidents:
            inc_lats.append(inc[1])
            inc_lngs.append(inc[2])
            # Draw collision alert text
            ax2.text(inc[2] + 0.0005, inc[1] + 0.0005, f"Collision Alert: {inc[0]}", color=c_conflict, fontsize=7, fontweight='bold')
        ax2.scatter(inc_lngs, inc_lats, color=c_conflict, marker='X', s=70, zorder=6, label='Spatial Conflict Zone')
    
    ax2.legend(loc='lower left', fontsize=8, framealpha=0.1)

    # --- PANEL 3: MAKE WAY REROUTING (RESOLVED STATE) ---
    ax3.set_title('3. Make Way Rerouting (Resolved)', fontsize=12, fontweight='bold', pad=12, color='#ffffff')
    
    # Plot EMS actual route from telemetry
    cursor.execute("SELECT latitude, longitude FROM telemetry WHERE trip_id = 'EMS_UNIT_1' ORDER BY timestamp ASC")
    ems_tel_pts = cursor.fetchall()
    if ems_tel_pts:
        ems_lats, ems_lngs = zip(*ems_tel_pts)
        ax3.plot(ems_lngs, ems_lats, color=c_ems, linewidth=3, label='EMS Corridor Clear')
    else:
        ems_pts = polyline.decode(ems_trip[2]) # active polyline
        ems_lats, ems_lngs = zip(*ems_pts)
        ax3.plot(ems_lngs, ems_lats, color=c_ems, linewidth=3, label='EMS Corridor Clear')
    
    # Plot Civilian final routes from telemetry
    has_green_label = False
    has_grey_label = False
    for civ in civ_trips:
        cursor.execute("SELECT latitude, longitude FROM telemetry WHERE trip_id = ? ORDER BY timestamp ASC", (civ[0],))
        civ_tel_pts = cursor.fetchall()
        if civ_tel_pts:
            lats, lngs = zip(*civ_tel_pts)
            is_rerouted = civ[0] in [inc[0] for inc in incidents]
            
            if is_rerouted:
                lbl = 'Rerouted Civilian (Detour)' if not has_green_label else ""
                has_green_label = True
                ax3.plot(lngs, lats, color=c_reroute, linewidth=2, label=lbl)
            else:
                lbl = 'Normal Civilian Route' if not has_grey_label else ""
                has_grey_label = True
                ax3.plot(lngs, lats, color=c_civ, linewidth=1.5, alpha=0.6, label=lbl)
            
    # Mark EMS start and end
    ax3.scatter(ems_original_lngs[0], ems_original_lats[0], color='#ffffff', marker='o', s=40, zorder=5)
    ax3.scatter(ems_original_lngs[-1], ems_original_lats[-1], color=c_ems, marker='*', s=80, zorder=5)
    ax3.legend(loc='lower left', fontsize=8, framealpha=0.1)
    
    conn.close()

    plt.tight_layout()
    output_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "make_way_impact_plot.png"))
    plt.savefig(output_path, facecolor='#0f0f15', edgecolor='none')
    plt.close()
    print(f"Sleek 3-Panel Matplotlib Impact Plot generated successfully at: {output_path}")

if __name__ == "__main__":
    generate_three_panel_plot()
