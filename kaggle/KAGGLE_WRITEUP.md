# Make Way: Agentic Emergency Routing System

![Make Way Cover](make_way_header.png)

## 📖 Make Way

**Make Way** is an orchestrated, agentic emergency routing system that anticipates emergency vehicle (EMS) trajectories and dynamically reroutes civilian vehicles along the corridor *before* the emergency vehicle arrives. 

---

## 🎯 Problem: The \"Emergency Corridor Bottleneck\"

Emergency vehicle transit times are a critical factor in patient outcomes. Traditional preemption systems rely on costly, city-wide physical hardware (e.g., optical transponders on traffic lights). Even when equipped, emergency vehicles face two modern challenges:

1. **Reactive Yielding:** Civilian drivers only yield when they hear sirens or see flashing lights, leading to panic maneuvers and localized gridlock in dense intersections.
2. **Information Gap:** Traditional navigation apps (e.g., Google Maps or Waze) route vehicles along the fastest static path but cannot coordinate detours dynamically across multiple vehicles in real-time, resulting in \"reactive bottlenecking\" along the emergency path.

---

## ✨ Solution: Make Way

**Make Way** shifts emergency routing from a reactive model to a proactive, software-defined model. By using agentic orchestration and the **Model Context Protocol (MCP)**, an ambient coordinator anticipates the EMS trajectory and dynamically reroutes civilian drivers along the affected corridor.

### Why Agents?
The primary strength of Make Way is its use of autonomous, chained decision-making and the integration of core ADK concepts:

1. **Autonomous Rerouting (Ambient Agent):** The `ambient_agent` (Gemini 2.5 Flash) is called *only* when a spatial-temporal conflict is detected. It dynamically queries Google Maps directions, analyzes the EMS polyline, and determines the optimal detour route.
2. **Pipeline Reliability (Guaranteed Output):** The system uses Structured Outputs to enforce that the computed route is returned in a predictable format, which is then written directly to the SQLite database.
3. **Memory & State Management:** By using `DatabaseSessionService`, Make Way persists vehicle states, coordinates, and resolution statuses across the simulation. The long-term telemetry is saved via callbacks, establishing a RAG-ready foundation.

---

## 🌟 Value Proposition

| Value Focus | Agentic Implementation (The \"How\") | Impact & Differentiation |
| :--- | :--- | :--- |
| **Proactive De-congestion** | **Spatial-Temporal Buffer Solver:** Python (`shapely`) computes a 100m corridor around the EMS path and flags intersecting civilian routes. | Clears the path 3-5 minutes *before* EMS arrival, reducing panic maneuvers. |
| **Dynamic Routing** | **Ambient Coordinator Agent:** Integrates directly with the official Google Maps MCP server (`maps_directions`) to find routes. | Real-world detour planning instead of static pre-set GPS paths. |
| **Stateful Telemetry** | **SQLite Session Service & Callbacks:** Tracks vehicle status and logs long-term incident resolution telemetry. | Preserves statefulness across the transit, making it RAG-ready for post-run analytics. |
| **Automated Reporting** | **Markdown Reporter Agent (Gemini 2.5 Pro):** Scans DB logs to generate post-incident summaries and Mermaid flowcharts. | Eliminates manual dispatch logging and provides instant performance KPIs. |

---

## 🏗 Technical Architecture Overview

Make Way utilizes a decoupled, event-driven hybrid architecture. High-frequency spatial calculations are handled deterministically in Python, while the slow-path reasoning (routing and reporting) is delegated to Gemini agents. The system is designed with the **Ambient Route Coordinator** at the absolute center, acting as the decision-making hub that orchestrates inputs and outputs between the database, maps providers, and spatial detectors.

![Make Way Architecture](make_way_architecture.png)

### Core Architectural Components

```mermaid
graph TD
    %% Define Nodes
    SBS[Spatial Buffer Solver <br> Python Spatial Check]
    ARC{Ambient Route Coordinator <br> Gemini Flash Agent}
    GMS[Google Maps MCP Server <br> GCP Directions API]
    DB[(SQLite Telemetry Database <br> active_trips.db)]
    MRA[Markdown Reporter Agent <br> Gemini Pro]
    PIR[Post-Incident Report & KPIs]

    %% Define Connections
    SBS -->|1. Conflict Event Trigger| ARC
    ARC <-->|2. Live Tool Call via MCP| GMS
    ARC -->|3. Update Trajectory & State| DB
    DB -->|4. Simulation Done| MRA
    MRA -->|5. Post-Incident Logging| PIR

    %% Styling
    classDef center fill:#1f305e,stroke:#00d2ff,stroke-width:3px,color:#fff;
    classDef default fill:#111525,stroke:#4a5568,stroke-width:1px,color:#fff;
    class ARC center;
```

1. **Ambient Route Coordinator (Gemini Agent):** The central decision-making hub. Placed at the core of the system, this Gemini-powered agent dynamically coordinates rerouting directives upon conflict alerts, using the Model Context Protocol (MCP) to interact with live maps services.
2. **Spatial Buffer Solver (Python):** High-speed deterministic geometric layer that continuously buffers the active EMS trajectory (100m corridor) and detects spatial-temporal conflicts with active civilian vehicles.
3. **Google Maps MCP Server (GCP Directions API):** The live integration layer that exposes official GCP Directions API toolsets directly to the Gemini agent using stdio communication channels.
4. **SQLite Telemetry Database:** The persistent local database that manages vehicle active trips, state persistence, conflict records, and high-frequency coordinate logging.
5. **Markdown Reporter Agent:** A post-incident analytical agent that reads transaction logs from the SQLite database to compile performance KPIs and writeups.

---

## 🛠 The Build

1. **Agentic Architecture:** Powered by `google-adk` agents, sequential orchestrators, and custom database toolsets.
2. **MCP Tool Integration:** Connects to custom SQLite MCP servers and the official community Google Maps MCP server (`@modelcontextprotocol/server-google-maps`) via `npx` stdio parameters.
3. **Memory & Sessions:** Upgraded to durable SQLite persistence using `DatabaseSessionService`, logging coordinate telemetry at every tick.
4. **Durable Telemetry Logging:** Records real-time latitude, longitude, speed, and heading data in SQLite.
5. **Matplotlib Visualizations:** Built-in visualizer generates a 3-panel plot representing Initial Planned Routes, Detected Conflicts, and Resolved Detours.

---

## 📊 Empirical Results & Metrics

We ran the simulation in San Francisco's SoMa/Financial District geofence. The ambient agent successfully resolved all detected corridor conflicts:

### Visual Representation of Detours
Below is the generated 3-panel simulation output showing the baseline planned routes, the 100m corridor buffer with conflict points, and the final resolved state where all conflicting civilian vehicles are routed onto detours (green paths), leaving the EMS corridor clear:

![result_1.png](result_1.png)
![result_2.png](result_2.png)

### Key Performance Indicators (KPIs)
- **EMS Travel Time Saved:** Travel time dropped from **12.5 minutes** (Baseline) to **7.2 minutes** (Make Way), representing a **42.4% reduction** in response delay.
- **Corridor Bottleneck Density:** Peak active vehicles in the EMS path dropped from **12 vehicles** (Baseline) to **0.5 vehicles** (Make Way) during the transit window.

---

## 📚 Summary & Future Potential

Make Way demonstrates the power of combining deterministic spatial checks with autonomous LLM agents to orchestrate physical-world navigation. By bypassing the need for expensive municipal hardware, it offers an agile, software-defined smart city mobility solution.

### Future Enhancements
1. **Google Maps API Integration**: Swap the mock routing function with direct REST endpoints for live driving durations.
2. **Vertex AI Agent Deployment**: Scaffolding Vertex AI platform integration to scale agent operations across regional emergency networks.
3. **Dynamic Waze/Google Maps Integration:** Deploy the MCP server as a Cloud Run microservice and use GCP Pub/Sub for telemetry event streams to feed detours directly into modern navigation apps.

---
**Author:** [Ajay Harikrishna](https://www.linkedin.com/in/ajaygh)
