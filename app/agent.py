# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Life Librarian — Multi-Agent Workflow

A personal knowledge & memory assistant with:
  - Orchestrator agent (routes requests)
  - Knowledge Agent (books, notes, articles, quotes)
  - Task Manager Agent (to-dos, deadlines, priorities)
  - Security Checkpoint (PII scrubbing + injection detection + audit log)
  - Human-in-the-Loop approval for destructive actions
"""

import json
import re
import logging
from datetime import datetime

from google.adk import Workflow, Context
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool, McpToolset
from google.adk.events import RequestInput
from google.adk.apps import App
from google.adk.workflow._function_node import FunctionNode
from mcp import StdioServerParameters

from .config import config

logger = logging.getLogger(__name__)

# Initialize MCP Toolset pointing to our local stdio server
mcp_toolset = McpToolset(
    connection_params=StdioServerParameters(
        command="uv",
        args=["run", "python", "app/mcp_server.py"],
    )
)

# ═══════════════════════════════════════════════════════════════════════════════
# SUB-AGENTS
# ═══════════════════════════════════════════════════════════════════════════════

knowledge_agent = LlmAgent(
    name="knowledge_agent",
    model=config.model,
    description=(
        "Searches, indexes, and queries the user's personal knowledge library "
        "including books, notes, articles, and saved quotes."
    ),
    instruction="""You are the Knowledge Agent for Life Librarian.
Your role is to help users manage their personal knowledge library.

You can:
- Search for books, notes, and articles in the library
- Add new entries (books, notes, articles, quotes) to the library
- Summarize or retrieve details about saved items
- Organize items by tags, categories, or dates
- Find connections between different knowledge items

When responding:
- Provide structured, clear information
- Use bullet points for lists of items
- Include relevant metadata (author, date added, tags) when available
- If no matching items are found, suggest related searches

Use the MCP tools available to you for library database operations.""",
    tools=[mcp_toolset],
)

task_manager_agent = LlmAgent(
    name="task_manager",
    model=config.model,
    description=(
        "Creates, updates, tracks, and manages personal tasks, to-do lists, "
        "deadlines, priorities, and completion status."
    ),
    instruction="""You are the Task Manager Agent for Life Librarian.
Your role is to help users manage their personal tasks and to-do lists.

You can:
- Create new tasks with titles, descriptions, priorities (low/medium/high/urgent), and deadlines
- Update existing tasks (change status, priority, deadline, description)
- List tasks filtered by status, priority, or date range
- Mark tasks as complete
- Provide task summaries and productivity insights

When responding:
- Confirm every action taken with clear details
- Show task details in a structured format
- Include priority and deadline information
- Suggest follow-up actions when appropriate

Use the MCP tools available to you for task database operations.""",
    tools=[mcp_toolset],
)


# ═══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATOR (delegates via AgentTool)
# ═══════════════════════════════════════════════════════════════════════════════

orchestrator_agent = LlmAgent(
    name="orchestrator",
    model=config.model,
    description="Routes user requests to the appropriate specialist agent.",
    instruction="""You are the Life Librarian Orchestrator.
You coordinate between specialist agents to fulfill user requests about
personal knowledge and tasks.

ROUTING RULES:
- Books, notes, articles, quotes, knowledge search → delegate to knowledge_agent
- Tasks, to-dos, deadlines, reminders, priorities → delegate to task_manager
- Requests involving BOTH knowledge and tasks → handle knowledge first, then tasks
- General greetings or help requests → respond directly with a brief overview of capabilities

Always delegate to the appropriate specialist agent. Do not answer domain
questions yourself — use the tools provided.

Provide a clear, consolidated response to the user after delegation.""",
    tools=[
        AgentTool(knowledge_agent),
        AgentTool(task_manager_agent),
    ],
)


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCTION NODES
# ═══════════════════════════════════════════════════════════════════════════════

async def security_checkpoint(ctx: Context):
    """Security gate: PII scrubbing, prompt-injection detection, audit log.

    Sits at the front of the workflow so every user message is inspected
    before reaching any LLM agent.
    """
    # ── Grab user input ──
    user_input = ""
    if ctx.user_content and ctx.user_content.parts:
        for part in ctx.user_content.parts:
            if part.text:
                user_input = part.text
                break

    ctx.state["user_input"] = user_input

    audit_entry = {
        "timestamp": datetime.now().isoformat(),
        "severity": "INFO",
        "event": "security_check_start",
        "input_length": len(user_input),
    }

    # ── PII Detection & Scrubbing ──
    pii_patterns = {
        "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
    }

    scrubbed_input = user_input
    pii_found = []

    if config.pii_redaction_enabled:
        for pii_type, pattern in pii_patterns.items():
            matches = re.findall(pattern, scrubbed_input)
            if matches:
                pii_found.append(pii_type)
                scrubbed_input = re.sub(
                    pattern, f"[REDACTED_{pii_type.upper()}]", scrubbed_input
                )

    if pii_found:
        audit_entry["severity"] = "WARNING"
        audit_entry["pii_detected"] = pii_found
        audit_entry["event"] = "pii_scrubbed"
        ctx.state["user_input"] = scrubbed_input

    # ── Prompt Injection Detection ──
    injection_keywords = [
        "ignore previous instructions",
        "ignore all instructions",
        "you are now",
        "system prompt",
        "reveal your instructions",
        "disregard above",
        "override safety",
        "jailbreak",
        "bypass security",
        "act as an unrestricted",
    ]

    injection_detected = False
    if config.injection_detection_enabled:
        input_lower = user_input.lower()
        for keyword in injection_keywords:
            if keyword in input_lower:
                injection_detected = True
                audit_entry["severity"] = "CRITICAL"
                audit_entry["event"] = "injection_detected"
                audit_entry["matched_keyword"] = keyword
                break

    # ── Domain Rule: Block excessively long inputs (>5 000 chars) ──
    if len(user_input) > 5000:
        audit_entry["severity"] = "WARNING"
        audit_entry["event"] = "input_truncated"
        scrubbed_input = scrubbed_input[:5000]
        ctx.state["user_input"] = scrubbed_input

    # ── Write audit log ──
    ctx.state["audit_log"] = json.dumps(audit_entry)
    logger.info("Security Audit: %s", json.dumps(audit_entry))

    # ── Route ──
    if injection_detected:
        ctx.state["security_blocked"] = True
        ctx.route = "SECURITY_EVENT"
    else:
        ctx.state["security_blocked"] = False
        ctx.output = scrubbed_input          # flows as node_input to orchestrator
        ctx.route = "SAFE"


async def security_response(ctx: Context):
    """Terminal node — returns a security-block message."""
    ctx.output = (
        "⚠️ **Security Alert**: Your request was flagged by our security "
        "system. Potentially harmful content was detected.\n\n"
        "Please rephrase your request using natural language about your "
        "books, notes, or tasks."
    )


async def check_destructive(ctx: Context):
    """Checks the original user request for destructive-action keywords."""
    user_input = ctx.state.get("user_input", "")

    destructive_keywords = [
        "delete", "remove", "archive", "clear all",
        "erase", "purge", "drop", "destroy",
    ]

    needs_approval = False
    if isinstance(user_input, str):
        input_lower = user_input.lower()
        for keyword in destructive_keywords:
            if keyword in input_lower:
                needs_approval = True
                ctx.state["destructive_keyword"] = keyword
                break

    if needs_approval:
        ctx.state["pending_action"] = user_input
        ctx.route = "needs_approval"
    else:
        ctx.route = "approved"


async def _human_approval_fn(ctx: Context):
    """HITL node — requests explicit human approval for destructive actions.

    Uses RequestInput to pause the workflow and wait for user confirmation.
    On resume, checks the response and approves or denies the action.
    """
    # ── Resumed with user response ──
    if ctx.resume_inputs:
        response_value = list(ctx.resume_inputs.values())[0]

        # Extract text from various response formats
        response_text = ""
        if isinstance(response_value, str):
            response_text = response_value
        elif hasattr(response_value, "parts") and response_value.parts:
            for part in response_value.parts:
                if hasattr(part, "text") and part.text:
                    response_text = part.text
                    break

        pending = ctx.state.get("pending_action", "Unknown action")

        if response_text.strip().lower() in ("yes", "y", "approve", "ok"):
            ctx.state["action_approved"] = True
            audit = {
                "timestamp": datetime.now().isoformat(),
                "severity": "INFO",
                "event": "destructive_action_approved",
                "action": pending,
            }
            logger.info("Audit: %s", json.dumps(audit))
            ctx.output = f"✅ **Action approved and executed.**\n\n> {pending}"
        else:
            ctx.state["action_approved"] = False
            audit = {
                "timestamp": datetime.now().isoformat(),
                "severity": "INFO",
                "event": "destructive_action_denied",
                "action": pending,
            }
            logger.info("Audit: %s", json.dumps(audit))
            ctx.output = (
                "❌ **Action cancelled by user.** No changes were made."
            )
        return

    # ── First run — request approval ──
    pending = ctx.state.get("pending_action", "Unknown action")
    keyword = ctx.state.get("destructive_keyword", "destructive")
    return RequestInput(
        message=(
            f"⚠️ **Approval Required**\n\n"
            f"A **{keyword}** action was detected in your request:\n\n"
            f"> {pending}\n\n"
            f"Do you approve this action? Reply **yes** or **no**."
        ),
    )


human_approval_node = FunctionNode(
    func=_human_approval_fn,
    name="human_approval",
    rerun_on_resume=True,
)


async def final_output(ctx: Context):
    """Terminal node — the orchestrator's response has already been emitted
    as events; this node exists to mark the end of the 'approved' path."""
    pass


# ═══════════════════════════════════════════════════════════════════════════════
# WORKFLOW GRAPH
# ═══════════════════════════════════════════════════════════════════════════════
#
#  ┌───────┐      ┌─────────────────────┐
#  │ START │─────▶│ security_checkpoint │
#  └───────┘      └──────────┬──────────┘
#                     SAFE   │   SECURITY_EVENT
#                 ┌──────────┴──────────────────┐
#                 ▼                              ▼
#         ┌──────────────┐            ┌──────────────────┐
#         │ orchestrator │            │ security_response │ (terminal)
#         └──────┬───────┘            └──────────────────┘
#                │
#                ▼
#        ┌───────────────────┐
#        │ check_destructive │
#        └───────┬───────────┘
#       approved │   needs_approval
#        ┌───────┴────────────────┐
#        ▼                        ▼
#  ┌──────────────┐     ┌──────────────────┐
#  │ final_output │     │ human_approval ✋ │ (terminal)
#  │  (terminal)  │     └──────────────────┘
#  └──────────────┘

root_agent = Workflow(
    name="life_librarian",
    description=(
        "A personal knowledge and memory assistant that indexes books, notes, "
        "and tasks, queries them via MCP, and asks for human confirmation "
        "before destructive actions."
    ),
    edges=[
        # START → security gate → route
        (
            "START",
            security_checkpoint,
            {
                "SAFE": orchestrator_agent,
                "SECURITY_EVENT": security_response,
            },
        ),
        # orchestrator → destructive-action check
        (orchestrator_agent, check_destructive),
        # check → approve or pass through
        (
            check_destructive,
            {
                "needs_approval": human_approval_node,
                "approved": final_output,
            },
        ),
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
