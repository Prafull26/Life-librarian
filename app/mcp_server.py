# ruff: noqa
import json
import os
from pathlib import Path
from datetime import datetime
from typing import List, Optional
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("Life Librarian Database Server")

DB_FILE = Path("library_db.json")

def load_db() -> dict:
    if not DB_FILE.exists():
        initial_data = {
            "knowledge_items": [
                {
                    "id": 1,
                    "title": "Welcome Note",
                    "content": "Welcome to Life Librarian! This is your personal library for notes, books, articles, and quotes.",
                    "item_type": "note",
                    "tags": ["welcome", "getting-started"],
                    "created_at": datetime.now().isoformat()
                }
            ],
            "tasks": [
                {
                    "id": 1,
                    "title": "Explore Life Librarian",
                    "description": "Try adding a note or a task to see how the assistant works.",
                    "status": "pending",
                    "priority": "medium",
                    "deadline": None,
                    "created_at": datetime.now().isoformat()
                }
            ]
        }
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(initial_data, f, indent=2)
        return initial_data
    
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        # Fallback if file is corrupted
        return {"knowledge_items": [], "tasks": []}

def save_db(data: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

# ═══════════════════════════════════════════════════════════════════════════════
# KNOWLEDGE TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def add_knowledge_item(title: str, content: str, item_type: str, tags: Optional[List[str]] = None) -> str:
    """Add a new item (book, note, article, or quote) to the knowledge library.
    
    Args:
        title: The title of the book, note, article, or quote description.
        content: The text content, summary, or details.
        item_type: The type of item (must be 'book', 'note', 'article', or 'quote').
        tags: Optional list of tags to categorize the item.
    """
    db = load_db()
    items = db.get("knowledge_items", [])
    
    next_id = max([item["id"] for item in items], default=0) + 1
    new_item = {
        "id": next_id,
        "title": title,
        "content": content,
        "item_type": item_type.lower().strip(),
        "tags": [t.lower().strip() for t in tags] if tags else [],
        "created_at": datetime.now().isoformat()
    }
    
    items.append(new_item)
    db["knowledge_items"] = items
    save_db(db)
    
    return f"Successfully added {item_type} '{title}' with ID {next_id} and tags: {new_item['tags']}."

@mcp.tool()
def search_knowledge_items(query: Optional[str] = None, tags: Optional[List[str]] = None, item_type: Optional[str] = None) -> str:
    """Search and filter items in the knowledge library.
    
    Args:
        query: Optional search keyword to look for in title or content.
        tags: Optional list of tags (item must match at least one).
        item_type: Optional filter by item type ('book', 'note', 'article', or 'quote').
    """
    db = load_db()
    items = db.get("knowledge_items", [])
    
    results = []
    for item in items:
        # Filter by type
        if item_type and item["item_type"] != item_type.lower().strip():
            continue
            
        # Filter by tags
        if tags:
            item_tags = set(item.get("tags", []))
            filter_tags = set(t.lower().strip() for t in tags)
            if not item_tags.intersection(filter_tags):
                continue
                
        # Filter by query
        if query:
            q = query.lower().strip()
            title_match = q in item["title"].lower()
            content_match = q in item["content"].lower()
            if not (title_match or content_match):
                continue
                
        results.append(item)
        
    if not results:
        return "No matching knowledge items found in the library."
        
    output = []
    for r in results:
        output.append(
            f"[{r['id']}] {r['item_type'].upper()}: {r['title']}\n"
            f"Content: {r['content']}\n"
            f"Tags: {', '.join(r.get('tags', []))}\n"
            f"Created: {r['created_at']}\n"
            f"---"
        )
    return "\n".join(output)

@mcp.tool()
def delete_knowledge_item(item_id: int) -> str:
    """Delete a knowledge item from the library by its ID.
    
    Args:
        item_id: The unique ID of the knowledge item to delete.
    """
    db = load_db()
    items = db.get("knowledge_items", [])
    
    initial_len = len(items)
    items = [item for item in items if item["id"] != item_id]
    
    if len(items) == initial_len:
        return f"Knowledge item with ID {item_id} not found."
        
    db["knowledge_items"] = items
    save_db(db)
    return f"Successfully deleted knowledge item with ID {item_id}."

# ═══════════════════════════════════════════════════════════════════════════════
# TASK TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def add_task(title: str, description: str, priority: str = "medium", deadline: Optional[str] = None) -> str:
    """Add a new task to the task list.
    
    Args:
        title: Title of the task.
        description: Description of the task.
        priority: Priority of the task ('low', 'medium', 'high', 'urgent').
        deadline: Optional deadline date (e.g., YYYY-MM-DD).
    """
    db = load_db()
    tasks = db.get("tasks", [])
    
    next_id = max([t["id"] for t in tasks], default=0) + 1
    new_task = {
        "id": next_id,
        "title": title,
        "description": description,
        "status": "pending",
        "priority": priority.lower().strip(),
        "deadline": deadline,
        "created_at": datetime.now().isoformat()
    }
    
    tasks.append(new_task)
    db["tasks"] = tasks
    save_db(db)
    
    return f"Successfully added task '{title}' with ID {next_id} and priority: {priority}."

@mcp.tool()
def update_task(task_id: int, status: Optional[str] = None, priority: Optional[str] = None, deadline: Optional[str] = None) -> str:
    """Update an existing task status, priority, or deadline.
    
    Args:
        task_id: The ID of the task to update.
        status: Optional new status (e.g., 'pending', 'in_progress', 'completed').
        priority: Optional new priority ('low', 'medium', 'high', 'urgent').
        deadline: Optional new deadline date (e.g., YYYY-MM-DD or None to clear).
    """
    db = load_db()
    tasks = db.get("tasks", [])
    
    found = False
    for t in tasks:
        if t["id"] == task_id:
            if status:
                t["status"] = status.lower().strip()
            if priority:
                t["priority"] = priority.lower().strip()
            if deadline is not None:
                t["deadline"] = deadline if deadline != "" else None
            found = True
            break
            
    if not found:
        return f"Task with ID {task_id} not found."
        
    db["tasks"] = tasks
    save_db(db)
    return f"Successfully updated task {task_id}."

@mcp.tool()
def list_tasks(status: Optional[str] = None, priority: Optional[str] = None) -> str:
    """List and filter tasks.
    
    Args:
        status: Optional filter by status ('pending', 'in_progress', 'completed').
        priority: Optional filter by priority ('low', 'medium', 'high', 'urgent').
    """
    db = load_db()
    tasks = db.get("tasks", [])
    
    results = []
    for t in tasks:
        if status and t["status"] != status.lower().strip():
            continue
        if priority and t["priority"] != priority.lower().strip():
            continue
        results.append(t)
        
    if not results:
        return "No matching tasks found."
        
    output = []
    for t in results:
        deadline_str = t['deadline'] if t.get('deadline') else 'None'
        output.append(
            f"[{t['id']}] TASK: {t['title']}\n"
            f"Description: {t['description']}\n"
            f"Status: {t['status'].upper()} | Priority: {t['priority'].upper()}\n"
            f"Deadline: {deadline_str}\n"
            f"Created: {t['created_at']}\n"
            f"---"
        )
    return "\n".join(output)

@mcp.tool()
def delete_task(task_id: int) -> str:
    """Delete a task from the list by its ID.
    
    Args:
        task_id: The unique ID of the task to delete.
    """
    db = load_db()
    tasks = db.get("tasks", [])
    
    initial_len = len(tasks)
    tasks = [t for t in tasks if t["id"] != task_id]
    
    if len(tasks) == initial_len:
        return f"Task with ID {task_id} not found."
        
    db["tasks"] = tasks
    save_db(db)
    return f"Successfully deleted task with ID {task_id}."

if __name__ == "__main__":
    # Start the server on stdio transport
    mcp.run()
