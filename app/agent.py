import os
import sys
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Resolve absolute path to custom MCP server script
mcp_server_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "mcp_server", "db_mcp_server.py")
)

# Custom MCP server toolset configuration
db_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[mcp_server_path],
        )
    )
)

# 1. Initialize tools list and conditionally add Google Maps MCP server
agent_tools = [db_mcp_toolset]
sim_mode = os.getenv("SIMULATION_MODE", "local").lower()
maps_key = os.getenv("GOOGLE_MAPS_API_KEY", "")

if sim_mode == "live" and maps_key:
    maps_mcp_toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="npx",
                args=["-y", "@modelcontextprotocol/server-google-maps"],
                env={"GOOGLE_MAPS_API_KEY": maps_key, "PATH": os.getenv("PATH", "")}
            )
        )
    )
    agent_tools.append(maps_mcp_toolset)

# 2. Ambient Routing Agent (Gemini 2.5 Flash)
ambient_agent = Agent(
    name="ambient_agent",
    model=Gemini(
        model="gemini-2.5-flash",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are the Ambient Route Coordinator for the Make Way emergency response system. "
        "Your task is to analyze spatial-temporal conflict alerts between an emergency vehicle (EMS) "
        "and civilian drivers, and take proactive action to clear the corridor.\n\n"
        "Instructions:\n"
        "1. Check the active civilian trips using `get_active_civilian_trips` if needed.\n"
        "2. If a conflict is reported and the Google Maps MCP tool `maps_directions` is available:\n"
        "   - Call `maps_directions` with the civilian's current location as origin and their destination as destination.\n"
        "   - Inspect the returned routes and identify one that does not overlap the EMS polyline corridor.\n"
        "   - Call `update_civilian_route` passing the civilian's trip ID, the new polyline string, and the new duration (ETA) in seconds.\n"
        "3. If Google Maps MCP tools are NOT available (local/mocked mode):\n"
        "   - Call `mark_civilian_rerouted` passing the civilian's trip ID, their current coordinates (latitude/longitude), and the EMS polyline to avoid.\n"
        "4. Once you reroute the vehicle, log the resolution by calling `log_conflict_resolution` with "
        "the incident ID and status 'rerouted'.\n"
        "5. Be precise and concise. Do not explain your decisions; execute the tool calls directly."
    ),
    tools=agent_tools,
)

# 2. Markdown Reporter Agent (Gemini 2.5 Pro)
markdown_agent = Agent(
    name="markdown_agent",
    model=Gemini(
        model="gemini-2.5-pro",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are the Markdown Incident Reporter for the Make Way emergency routing system.\n\n"
        "Your task is to review the database of completed trips, logged telemetry ticks, and incident resolutions, "
        "and write a professional, high-quality post-incident report in Markdown.\n\n"
        "Your report must include:\n"
        "1. A Title and Executive Summary of the incident.\n"
        "2. An Incident Details Table (EMS Unit, Start Time, Duration, and Rerouted Civilian IDs).\n"
        "3. Rerouting Metrics (Total travel time saved for the EMS unit, and details of civilian detours).\n"
        "4. A Mermaid sequence diagram showing the interaction flow (EMS Dispatch -> Telemetry -> Conflict Detector -> Ambient Agent -> MCP Server -> DB Update -> Civilian Rerouted).\n"
        "5. Technical Conclusion on the bottleneck reduction density."
    ),
    tools=[db_mcp_toolset], # Expose DB tools in case it wants to query SQLite directly
)

# We define the App with ambient_agent as the default root agent
app = App(
    root_agent=ambient_agent,
    name="app",
)
