import os
import asyncio
import sys
import time

# Load env variables first
from dotenv import load_dotenv
load_dotenv()

# Add current directory to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from ems_simulator import db_manager, ems_generator, spatial_check, visualizer
from app.agent import ambient_agent, markdown_agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

async def run_agent_for_conflict(conflict, ems_trip, civ_trip):
    """
    Spawns the ADK Runner to invoke the ambient_agent for resolving a conflict.
    """
    print(f"\n[AGENT] Alerting Ambient Agent of conflict: {conflict['incident_id']}")
    
    session_service = InMemorySessionService()
    session_id = f"session_{conflict['incident_id']}"
    await session_service.create_session(app_name="app", user_id="system", session_id=session_id)
    
    runner = Runner(agent=ambient_agent, app_name="app", session_service=session_service)
    
    # We formulate a descriptive prompt with all spatial details
    prompt = (
        f"Alert: Spatial-temporal conflict detected between EMS and civilian vehicle!\n"
        f"  Incident ID: {conflict['incident_id']}\n"
        f"  EMS Trip ID: {conflict['ems_trip_id']}\n"
        f"  EMS Polyline: {ems_trip['polyline']}\n"
        f"  Civilian Trip ID: {conflict['civilian_trip_id']}\n"
        f"  Civilian Current Location: {conflict['conflict_latitude']},{conflict['conflict_longitude']}\n"
        f"  EMS projected arrival offset: {conflict['ems_time_to_intersect']:.1f}s\n"
        f"  Civilian projected arrival offset: {conflict['civ_time_to_intersect']:.1f}s\n\n"
        "Analyze this and reroute the civilian vehicle immediately to avoid the EMS corridor."
    )
    
    try:
        # Check if API key is set
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key or api_key == "YOUR_GEMINI_API_KEY":
            raise ValueError("No valid GEMINI_API_KEY found in .env")
            
        async for event in runner.run_async(
            user_id="system",
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        ):
            if event.is_final_response():
                if event.content and event.content.parts:
                    print(f"[AGENT RESPONSE] {event.content.parts[0].text.strip()}")
                else:
                    print(f"[AGENT RESPONSE] Received final response without text content.")
    except Exception as e:
        print(f"[AGENT ERROR] {e}")
        print(f"[AGENT FALLBACK] Mocking agent reroute decision due to API key constraint...")
        
        # Call tool functions directly
        from mcp_server import db_mcp_server
        result = db_mcp_server.mark_civilian_rerouted(
            trip_id=conflict["civilian_trip_id"],
            current_lat=conflict["conflict_latitude"],
            current_lng=conflict["conflict_longitude"],
            avoid_polyline=ems_trip["polyline"]
        )
        print(f"[AGENT FALLBACK RESULT] {result}")
        db_mcp_server.log_conflict_resolution(conflict["incident_id"], "rerouted")
    except Exception as e:
        print(f"[AGENT ERROR] Failed to run routing agent: {e}")

async def run_incident_reporter():
    """
    Spawns the ADK Runner to invoke the markdown_agent for generating the post-incident report.
    """
    print("\n[REPORT] Invoking Markdown Reporter Agent...")
    session_service = InMemorySessionService()
    session_id = "report_session"
    await session_service.create_session(app_name="app", user_id="system", session_id=session_id)
    
    runner = Runner(agent=markdown_agent, app_name="app", session_service=session_service)
    
    prompt = (
        "The simulation has finished. Review the database tables (trips, telemetry, incidents) "
        "and generate a comprehensive post-incident report in Markdown format with a Mermaid sequence diagram."
    )
    
    report_content = ""
    try:
        async for event in runner.run_async(
            user_id="system",
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        ):
            if event.is_final_response():
                if event.content and event.content.parts:
                    report_content = event.content.parts[0].text.strip()
                else:
                    report_content = "Failed to generate report from LLM agent."
                
        # Save to file
        report_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "post_incident_report.md"))
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_content)
        print(f"[REPORT] Post-incident report saved successfully to {report_path}")
    except Exception as e:
        print(f"[REPORT ERROR] Failed to generate incident report: {e}")

async def main():
    print("="*60)
    print("STARTING MAKE WAY SIMULATION RUNNER")
    print("="*60)
    
    # 1. Initialize simulation fleet (1 EMS, 10 civilians)
    ems_generator.setup_simulation_fleet(num_civilians=10)
    
    sim_mode = ems_generator.SIMULATION_MODE.upper()
    print(f"Run Mode: {sim_mode}")
    if sim_mode == "LIVE":
        print("Using Live Google Maps Directions API & Google Maps MCP Server.")
    else:
        print("Using Local Offline Mock Manhattan-Grid Routing.")
    print("="*60)
    
    # 2. Start simulation clock
    # Telemetry ticks run at T = [0..150] seconds
    simulation_duration_seconds = 120
    tick_rate = 1.0 # 1 simulation second per loop iteration
    real_time_multiplier = 0.05 # accelerated speed (50ms per tick)
    
    print("\nStarting simulation event loop...")
    
    for t in range(simulation_duration_seconds):
        active_trips = db_manager.get_active_trips()
        if not active_trips:
            print("No active trips remaining. Ending simulation.")
            break
            
        # Check if EMS unit is still active
        ems_unit = next((x for x in active_trips if x["vehicle_type"] == "EMS"), None)
        if not ems_unit:
            print("EMS unit completed its route. Ending simulation.")
            break
            
        print(f"\n--- Simulation Time: T = {t} seconds ---")
        
        # Update vehicle positions and log telemetry
        for trip in active_trips:
            elapsed = t - trip["start_time"]
            if elapsed < 0:
                continue # vehicle has not started yet
                
            progress = elapsed / trip["eta"]
            if progress >= 1.0:
                # Mark completed
                db_manager.mark_trip_completed(trip["trip_id"])
                print(f"Vehicle {trip['trip_id']} reached destination.")
                continue
                
            # Interpolate coordinates
            lat, lng = ems_generator.get_polyline_coordinate(trip["polyline"], progress)
            # Estimate speed
            speed = 11.0 # default baseline speed (m/s)
            db_manager.log_telemetry(trip["trip_id"], float(t), lat, lng, speed)
            
            # Log progress printing
            if trip["vehicle_type"] == "EMS":
                print(f"  EMS Location: ({lat:.5f}, {lng:.5f}) | Progress: {progress*100:.1f}%")
                
        # 3. Spatial-temporal conflict checks
        conflicts = spatial_check.detect_conflicts(float(t))
        if conflicts:
            print(f"  [CONFLICT DETECTED] {len(conflicts)} active conflict zone(s) identified!")
            for conflict in conflicts:
                civ_trip = next((x for x in active_trips if x["trip_id"] == conflict["civilian_trip_id"]), None)
                if civ_trip and civ_trip["status"] == "active":
                    # Run the agent to reroute the civilian vehicle
                    await run_agent_for_conflict(conflict, ems_unit, civ_trip)
                else:
                    print(f"  Incident {conflict['incident_id']} already addressed or vehicle completed.")
                    
        # Sleep for accelerated real-time simulation
        await asyncio.sleep(real_time_multiplier)
        
    print("\nSimulation ended.")
    
    # 3. Generate 3-panel visualization plot
    visualizer.generate_three_panel_plot()
    
    # 4. Generate post-incident report
    # Only run report generation if API key is provided
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key and api_key != "YOUR_API_KEY":
        await run_incident_reporter()
    else:
        print("\n[REPORT] Skipping report generation: GEMINI_API_KEY not configured in .env.")
        
    print("="*60)
    print("MAKE WAY SIMULATION RUN COMPLETED")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
