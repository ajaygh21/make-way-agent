# 🚦 Make Way: Agentic Emergency Routing System

**Make Way** is an orchestrated, agentic emergency routing system that proactive de-congests emergency corridors by predicting emergency vehicle (EMS) paths and dynamically rerouting civilian drivers. Powered by **Google ADK** and **Gemini 2.5**, the system shifts emergency routing from a reactive model to a proactive, software-defined model.

By using a deterministic spatial-temporal solver in Python combined with the **Model Context Protocol (MCP)**, an ambient coordinator anticipates the EMS trajectory and dynamically routes civilian drivers onto detours *before* the emergency vehicle arrives.

---

## 🏗️ Architecture Design & System Flow

Make Way uses a decoupled hybrid architecture, combining fast deterministic calculations in Python with slow-path reasoning and tool execution in Gemini.

```
                  ┌─────────────────────────────────────────┐
                  │          Spatial Buffer Solver          │
                  │   (Shapely 100m geometric corridor)     │
                  └────────────────────┬────────────────────┘
                                       │
                                       │ 1. Alert (T=10s)
                                       ▼
                  ┌─────────────────────────────────────────┐
                  │      Ambient Route Coordinator          │
                  │        (Gemini 2.5 Flash Agent)         │
                  └────────────┬─────────────────────┬──────┘
                               │                     │
      2. Live Directions (MCP) │                     │ 2. Fallback Grid Route (Local)
                               ▼                     ▼
        ┌─────────────────────────────┐       ┌─────────────────────────────┐
        │    Google Maps MCP Server   │       │     Local Mock Router       │
        │   (GCP Directions API)      │       │     (Manhattan-grid)        │
        └──────────────┬──────────────┘       └──────────────┬──────────────┘
                       │                                     │
                       └──────────────────┬──────────────────┘
                                          │
                                          │ 3. Update Trajectory & State
                                          ▼
                  ┌─────────────────────────────────────────┐
                  │        SQLite Telemetry Database        │
                  │    (Trips, Telemetry, Incidents)        │
                  └────────────────────┬────────────────────┘
                                       │
                                       │ 4. Compile Performance KPIs
                                       ▼
                  ┌─────────────────────────────────────────┐
                  │        Markdown Reporter Agent          │
                  │          (Gemini 2.5 Pro Agent)         │
                  └────────────────────┬────────────────────┘
                                       │
                                       ▼
                  ┌─────────────────────────────────────────┐
                  │      Post-Incident Markdown Report      │
                  │       (Mermaid Flowcharts & KPIs)       │
                  └─────────────────────────────────────────┘
```

### 1. Core Architectural Components
1. **Ambient Route Coordinator (Gemini 2.5 Flash)**: The central decision-making hub. Placed at the core of the system, this agent dynamically coordinates rerouting directives upon conflict alerts. It uses MCP to communicate with Google Maps (live mode) or falls back to local database routing (local mode).
2. **Spatial Buffer Solver (Python)**: High-speed deterministic geometric layer that continuously buffers the active EMS trajectory (100m corridor) and detects spatial-temporal conflicts with active civilian vehicles.
3. **Google Maps MCP Server (GCP Directions API)**: The live integration layer that exposes official GCP Directions API toolsets directly to the Gemini agent using standard input/output streams.
4. **SQLite Telemetry Database**: The persistent local database that manages vehicle active trips, state persistence, conflict records, and high-frequency coordinate logging.
5. **Markdown Reporter Agent (Gemini 2.5 Pro)**: A post-incident analytical agent that reads transaction logs from the SQLite database to compile performance KPIs and writeups.

---

## 📁 Project Structure

```
make-way-app/
└── make-way-agent/
    ├── app/                      # ADK Agent definitions
    │   └── agent.py              # ambient_agent (Flash) & markdown_agent (Pro)
    ├── ems_simulator/            # Core Simulation engine
    │   ├── db_manager.py         # SQLite schema & telemetry logging
    │   ├── ems_generator.py      # GPS streamer & fleet initialization
    │   ├── spatial_check.py      # Shapely corridor & temporal collision buffer
    │   ├── mock_maps.py          # Manhattan-grid mock directions router
    │   └── visualizer.py         # Matplotlib 3-panel plot generator
    ├── mcp_server/               # Custom MCP server
    │   └── db_mcp_server.py      # FastMCP SQLite database tool server
    ├── kaggle/                   # Showcase assets
    │   ├── make_way_showcase.ipynb  # Interactive Folium & Matplotlib notebook
    │   ├── KAGGLE_WRITEUP.md     # Capstone project writeup
    │   ├── make_way_header.png   # Neon-dark smart city cover image
    │   └── make_way_architecture.png  # Technical architecture HUD diagram
    ├── .env                      # Mode configuration (API keys omitted)
    ├── simulation_runner.py      # Master tick loop orchestrator
    ├── pyproject.toml            # Dependencies & metadata
    └── uv.lock                   # Lockfile
```

---

## ⚙️ Configuration & Modes

The project supports two simulation modes configured via `SIMULATION_MODE` in the `.env` file:

1. **Local Mode (`SIMULATION_MODE=local`)**: Runs 100% offline and free. It simulates paths using a Manhattan grid-routing algorithm (`mock_maps.py`) and resolves conflicts using offline database tool fallbacks.
2. **Live Mode (`SIMULATION_MODE=live`)**: Connects to the real Google Maps API and spawns the official `@modelcontextprotocol/server-google-maps` MCP server locally via `npx` so the agent can query real routes and compute detours dynamically.
   * *Note: If `GOOGLE_MAPS_API_KEY` is missing in live mode, the system prints a warning and automatically falls back to local mode.*

---

## 🚀 Execution Guide

### Prerequisites
* Python 3.11+
* [uv](https://github.com/astral-sh/uv) (Fast Python Package Installer and Manager)

### Step 1: Install Dependencies
Ensure you are in the `make-way-agent` directory and run:
```bash
uv sync
```

### Step 2: Configure Environment
Copy or create a `.env` file in the root directory:
```env
# Simulation Mode: 'local' (offline, Manhattan-grid) or 'live' (Google Maps API + Maps MCP)
SIMULATION_MODE=local

# API Keys (Provide your own for LIVE mode, or leave default placeholders for local offline mode)
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GOOGLE_MAPS_API_KEY=YOUR_GOOGLE_MAPS_API_KEY
GOOGLE_API_KEY=YOUR_GEMINI_API_KEY
```

> [!NOTE]
> The project runs out-of-the-box in **local mode** without requiring any active API keys.

### Step 3: Run the Simulation
Execute the master orchestrator to run the simulation clock (runs to completion until all vehicles arrive at their destinations):
```bash
uv run python3 simulation_runner.py
```

### Step 4: View the Visualizations
Once the simulation completes:
1. Open the generated 3-panel Matplotlib comparison plot:
   ```bash
   open make_way_impact_plot.png
   ```
   * *Panel 1 (Planned Routes)*: Displays the initial paths of all vehicles. The EMS unit is highlighted in neon red, and civilian vehicles are shown in muted grey.
   * *Panel 2 (Conflict Hotspots)*: Displays the EMS route buffer (100m corridor) along with conflict hotspots where civilian vehicles are projected to cross paths.
   * *Panel 3 (Make Way Rerouting)*: Displays the final routes after conflict resolution. Rerouted civilian vehicles are shown in neon green taking detours, leaving the EMS corridor clear.
2. Review the auto-generated post-incident Markdown report and Mermaid sequence diagram:
   ```bash
   cat post_incident_report.md
   ```

---

## 📊 Kaggle Showcase Deliverables
The files ready for Kaggle competition showcase and writeups are stored under the `kaggle/` folder:
- **Jupyter Notebook**: [make_way_showcase.ipynb](kaggle/make_way_showcase.ipynb)
- **Technical Writeup**: [KAGGLE_WRITEUP.md](kaggle/KAGGLE_WRITEUP.md)

---
**Author:** [Ajay Harikrishna](https://www.linkedin.com/in/ajaygh)
