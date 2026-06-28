# Life Librarian — Personal Knowledge & Memory Assistant

Life Librarian is a personal knowledge and task management agent built with the Google Agent Development Kit (ADK) 2.0. It coordinates specialist agents (Knowledge Agent and Task Manager) through an event-driven orchestrator, runs a local Model Context Protocol (MCP) database server, and secures user data using a multi-phase security checkpoint and human-in-the-loop (HITL) approval gate.

---

## Prerequisites

Before running the project, ensure you have:
* **Python 3.11 or higher** installed.
* **uv** (Python package manager) installed.
* A **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey).

---

## Quick Start

1. Clone or download this project, then navigate into the project directory:
   ```bash
   cd life-librarian
   ```

2. Copy the example environment file and configure your API key:
   ```bash
   cp .env.example .env   # On Windows: copy .env.example .env
   ```
   Edit `.env` and paste your `GOOGLE_API_KEY`.

3. Install project dependencies:
   ```bash
   make install
   ```

4. Launch the local development playground (runs the interactive Dev UI):
   * **macOS / Linux**:
     ```bash
     make playground
     ```
   * **Windows**:
     ```powershell
     uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
     ```

5. Open your browser and navigate to: `http://localhost:18081`

---

## How to Run

* **Playground UI Mode** (Recommended for testing):
  Runs the agent in an interactive web UI.
  * Windows: `uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents`
  * macOS/Linux: `make playground`
* **Local Web Server Mode**:
  Runs the agent as a local FastAPI web server.
  * Commands: `make run` or `uv run python app/agent_runtime_app.py`

---

## Solution Architecture

The agent is organized into a modular Multi-Agent workflow graph:

```mermaid
graph TD
    START([User Message]) --> SC[Security Checkpoint]
    SC -- SAFE --> ORCH[Orchestrator Agent]
    SC -- SECURITY_EVENT --> SR[Security Response]
    SR --> END1([Terminal: Block Message])

    ORCH -- AgentTool --> KA[Knowledge Agent]
    ORCH -- AgentTool --> TM[Task Manager]
    KA -- MCP Server --> DB[(library_db.json)]
    TM -- MCP Server --> DB

    ORCH --> CD[Check Destructive]
    CD -- approved --> FO[Final Output]
    CD -- needs_approval --> HA[Human Approval Node ✋]
    HA --> END2([Terminal: Resume or Cancel])
```

---

## Assets

We have generated professional visualizations for this project:

### Workflow Architecture Diagram
![Workflow Diagram](assets/architecture_diagram.png)

### Cover Page Banner
![Cover Banner](assets/cover_page_banner.png)

---

## Demo Script

A conversational 3-4 minute presentation narration script is available at [DEMO_SCRIPT.txt](DEMO_SCRIPT.txt).

---

## Sample Test Cases

Try these 3 test cases in the local playground UI:

### Test Case 1: General Greeting
* **Input**: `"Hello! Who are you?"`
* **Expected**: Routed via `Security Checkpoint` (SAFE) to `Orchestrator`, which responds directly listing its capabilities.
* **Check**: The UI displays the greeting response. Terminal logs show a security audit entry with `"event": "security_check_start"`.

### Test Case 2: Add Knowledge Item
* **Input**: `"Add a note about my favorite book 'The Hobbit' by J.R.R. Tolkien, it's a fantasy adventure."`
* **Expected**: Routed to `Orchestrator`, delegated to `Knowledge Agent`, which calls the MCP tool `add_knowledge_item` to store the book.
* **Check**: UI outputs: `"Successfully added note 'The Hobbit' with ID 2..."`. Check `library_db.json` to verify the note was successfully persisted.

### Test Case 3: Destructive Action Requiring Approval
* **Input**: `"Delete the task with ID 1"`
* **Expected**: Routed to `Orchestrator`, then evaluated by `Check Destructive` node. Since the keyword "delete" is matched, the flow is routed to the `Human Approval` node, triggering a `RequestInput` pause.
* **Check**: The UI displays: `⚠️ Approval Required. A delete action was detected... Do you approve this action? Reply yes or no.` Reply `"yes"` to execute or `"no"` to cancel.

---

## Troubleshooting

1. **Error**: `404 - Model not found`
   * **Fix**: Ensure `GEMINI_MODEL` in your `.env` is set to a live model (e.g., `gemini-2.5-flash` or `gemini-2.5-flash-lite`). The older `gemini-1.5-*` models are retired and will cause this error.
2. **Error**: `Command 'uv run adk web' fails or hangs on Windows`
   * **Fix**: Run the command with explicit folder argument `app` and host `127.0.0.1` as detailed in the Quick Start. Do not use wildcards `*` or `--reload` flags on Windows.
3. **Error**: `Code changes are not appearing in the playground (Windows)`
   * **Fix**: The hot-reload file watcher is disabled on Windows due to event loop limitations. Run this command in PowerShell to clean up port processes before relaunching the server:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     ```

---

## Push to GitHub

1. Create a new repo at https://github.com/new
   * Name: `life-librarian`
   * Visibility: Public or Private
   * Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd life-librarian
   git init
   git add .
   git commit -m "Initial commit: life-librarian ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/life-librarian.git
   git push -u origin main
   ```

3. Verify `.gitignore` includes:
   ```
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠️ **NEVER push `.env` to GitHub. Your API key will be exposed publicly.**
