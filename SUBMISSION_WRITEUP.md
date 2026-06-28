# Submission Write-Up: Life Librarian

## Problem Statement
In the modern digital landscape, individuals are inundated with vast amounts of personal information—ranging from reading notes and research articles to daily tasks and goals. Often, these items are scattered across multiple unconnected tools (e.g., separate notes apps and to-do managers), resulting in fragmented knowledge and forgotten responsibilities.

**Life Librarian** solves this problem by providing a secure, consolidated, intelligent personal knowledge and task management agent. By combining Multi-Agent collaboration with a localized database and strong security safeguards, it acts as a single, unified interface for memory retrieval and action planning.

---

## Solution Architecture

Life Librarian utilizes a structured workflow graph that intercepts user messages with a security gate, directs safe queries to an Orchestrator agent, coordinates specialist sub-agents, and invokes a human approval node for destructive actions:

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

## Concepts Used

This project demonstrates the core features of the Google Agent Development Kit (ADK):

1. **ADK Workflow**: Maintained in [agent.py](app/agent.py#L371-L399), the `Workflow` class represents our stateful execution graph that handles node transitions and resumes paused tasks.
2. **LlmAgent**: Outlined in [agent.py](app/agent.py#L55-L136), we use three separate `LlmAgent` instances: `orchestrator_agent`, `knowledge_agent`, and `task_manager_agent`.
3. **AgentTool**: Declared in [agent.py](app/agent.py#L132-L135), the orchestrator agent delegates specific sub-tasks to the specialist agents using `AgentTool` definitions.
4. **MCP Server**: Implemented in [mcp_server.py](app/mcp_server.py), the Model Context Protocol (MCP) server runs locally, exposing CRUD tools that are wired into our agents using `McpToolset`.
5. **Security Checkpoint**: The `security_checkpoint` function node in [agent.py](app/agent.py#L143-L237) acts as a front-end guard, implementing safety checks and audit logging before forwarding data to LLMs.
6. **Agents CLI**: Project structured and generated using `agents-cli scaffold` to set up standard dependencies, configurations, and environment mappings.

---

## Security Design

Since a personal librarian handles sensitive information (e.g., private notes, contact details, account numbers), strong security controls are built directly into the graph:

* **PII Scrubbing**: Using compiled regex patterns, any emails, phone numbers, SSNs, or credit card numbers are replaced with `[REDACTED_TYPE]` before hitting the LLM, protecting user privacy.
* **Prompt Injection Detection**: Scans user inputs against known jailbreak/override keywords (e.g., `"ignore previous instructions"`), routing violations immediately to `security_response` to halt execution.
* **Structured Audit Logging**: Every execution triggers a JSON-formatted audit log specifying timestamp, event type, input details, and risk severity (`INFO`, `WARNING`, `CRITICAL`), written to standard application logs.
* **Domain Input Limits**: Rejects and truncates inputs exceeding 5,000 characters to prevent denial-of-service / buffer-overflow style attacks on the API.

---

## MCP Server Design

The local FastMCP database server (`app/mcp_server.py`) manages access to a localized JSON file (`library_db.json`), exposing 7 key tools:

### Knowledge Management Tools
* `add_knowledge_item`: Adds a new note, book, article, or quote with categories and tags.
* `search_knowledge_items`: Queries, filters, and displays saved library items.
* `delete_knowledge_item`: Deletes a knowledge item from the library by ID.

### Task Management Tools
* `add_task`: Creates new to-dos specifying description, priority (`low`, `medium`, `high`, `urgent`), and deadlines.
* `update_task`: Updates status (`pending`, `in_progress`, `completed`), priority, or deadlines.
* `list_tasks`: Searches and filters active tasks.
* `delete_task`: Deletes a task from the list by ID.

---

## Human-in-the-Loop (HITL) Flow

To prevent accidental data loss, destructive actions (such as deletion tools) trigger a pause in execution:

1. The `check_destructive` node in [agent.py](app/agent.py#L248-L271) inspects the user query for destructive keywords (`delete`, `remove`, etc.).
2. If found, the workflow transitions to the `human_approval_node` (using `RequestInput`), which pauses the execution and prompts the user in the UI:
   `Do you approve this action? Reply yes or no.`
3. Once the user replies in the UI, the workflow resumes:
   * Reply `"yes"`: Approves and triggers the deletion.
   * Reply `"no"`: Cancels the deletion and notifies the user.

---

## Demo Walkthrough

The workflow has been tested with 3 core user scenarios:

1. **Information Routing (Greeting)**:
   * Input: `"Hello! Who are you?"`
   * Logic: Intercepted by `security_checkpoint` (Safe) -> Routed to `orchestrator_agent` -> Direct conversational greeting describing capabilities.
2. **Knowledge Insertion (MCP Tool Call)**:
   * Input: `"Add a note about my favorite book 'The Hobbit' by J.R.R. Tolkien..."`
   * Logic: Intercepted by `security_checkpoint` (Safe) -> Routed to `orchestrator_agent` -> Delegated to `knowledge_agent` -> MCP Tool `add_knowledge_item` executed.
3. **Data Protection (HITL)**:
   * Input: `"Delete the task with ID 1"`
   * Logic: Intercepted by `security_checkpoint` (Safe) -> Routed to `orchestrator_agent` -> Delegated to `task_manager` -> Evaluated by `check_destructive` -> Transitions to `human_approval_node` (Workflow pauses and waits for user confirmation).

---

## Impact & Value Statement

Life Librarian empowers users to organize their professional and personal lives in a single, secure environment. By running fully locally and ensuring that PII is redacted and destructive actions require manual consent, it builds high-trust personal AI companions that can scale to arbitrary databases via standard Model Context Protocol integrations.
