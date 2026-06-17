import json
from datetime import date
from typing import Any, Optional

from pm_copilot.models.entities import (
    Milestone,
    Project,
    Risk,
    RiskSeverity,
    Sprint,
    Task,
    TaskPriority,
    TaskStatus,
)
from pm_copilot.storage.database import Database

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_project_context",
            "description": "Get full project context including tasks, sprints, milestones, risks, and summary metrics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "string", "description": "Project UUID"},
                },
                "required": ["project_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_tasks",
            "description": "Create one or more tasks for a project. Use for work breakdown, sprint planning, or backlog grooming.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "string"},
                    "tasks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "description": {"type": "string"},
                                "priority": {
                                    "type": "string",
                                    "enum": ["low", "medium", "high", "critical"],
                                },
                                "story_points": {"type": "integer"},
                                "assignee": {"type": "string"},
                                "epic": {"type": "string"},
                                "tags": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["title"],
                        },
                    },
                },
                "required": ["project_id", "tasks"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task_status",
            "description": "Update the status of a task.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": [
                            "backlog",
                            "todo",
                            "in_progress",
                            "in_review",
                            "done",
                            "blocked",
                        ],
                    },
                },
                "required": ["task_id", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_risk",
            "description": "Log a project risk with severity and mitigation plan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"],
                    },
                    "mitigation": {"type": "string"},
                    "owner": {"type": "string"},
                },
                "required": ["project_id", "title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_sprint",
            "description": "Create a new sprint for sprint planning.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "string"},
                    "name": {"type": "string"},
                    "goal": {"type": "string"},
                    "start_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                },
                "required": ["project_id", "name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_milestone",
            "description": "Create a project milestone.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "string"},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "target_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                },
                "required": ["project_id", "name"],
            },
        },
    },
]


class PMTools:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        handler = getattr(self, name, None)
        if not handler:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            result = handler(**arguments)
            return json.dumps(result, default=str)
        except Exception as exc:
            return json.dumps({"error": str(exc)})

    def get_project_context(self, project_id: str) -> dict:
        project = self.db.get_project(project_id)
        if not project:
            return {"error": f"Project not found: {project_id}"}

        return {
            "project": project.model_dump(),
            "tasks": [t.model_dump() for t in self.db.list_tasks(project_id)],
            "sprints": [s.model_dump() for s in self.db.list_sprints(project_id)],
            "milestones": [m.model_dump() for m in self.db.list_milestones(project_id)],
            "risks": [r.model_dump() for r in self.db.list_risks(project_id)],
            "summary": self.db.project_summary(project_id),
        }

    def create_tasks(self, project_id: str, tasks: list[dict]) -> dict:
        if not self.db.get_project(project_id):
            return {"error": f"Project not found: {project_id}"}

        created = []
        for item in tasks:
            task = Task(
                project_id=project_id,
                title=item["title"],
                description=item.get("description", ""),
                priority=TaskPriority(item.get("priority", "medium")),
                story_points=item.get("story_points"),
                assignee=item.get("assignee"),
                epic=item.get("epic"),
                tags=item.get("tags", []),
            )
            self.db.create_task(task)
            created.append(task.model_dump())

        return {"created_count": len(created), "tasks": created}

    def update_task_status(self, task_id: str, status: str) -> dict:
        task = self.db.get_task(task_id)
        if not task:
            return {"error": f"Task not found: {task_id}"}
        task.status = TaskStatus(status)
        self.db.update_task(task)
        return {"task": task.model_dump()}

    def create_risk(
        self,
        project_id: str,
        title: str,
        description: str = "",
        severity: str = "medium",
        mitigation: str = "",
        owner: Optional[str] = None,
    ) -> dict:
        if not self.db.get_project(project_id):
            return {"error": f"Project not found: {project_id}"}

        risk = Risk(
            project_id=project_id,
            title=title,
            description=description,
            severity=RiskSeverity(severity),
            mitigation=mitigation,
            owner=owner,
        )
        self.db.create_risk(risk)
        return {"risk": risk.model_dump()}

    def create_sprint(
        self,
        project_id: str,
        name: str,
        goal: str = "",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        if not self.db.get_project(project_id):
            return {"error": f"Project not found: {project_id}"}

        sprint = Sprint(
            project_id=project_id,
            name=name,
            goal=goal,
            start_date=date.fromisoformat(start_date) if start_date else None,
            end_date=date.fromisoformat(end_date) if end_date else None,
        )
        self.db.create_sprint(sprint)
        return {"sprint": sprint.model_dump()}

    def create_milestone(
        self,
        project_id: str,
        name: str,
        description: str = "",
        target_date: Optional[str] = None,
    ) -> dict:
        if not self.db.get_project(project_id):
            return {"error": f"Project not found: {project_id}"}

        milestone = Milestone(
            project_id=project_id,
            name=name,
            description=description,
            target_date=date.fromisoformat(target_date) if target_date else None,
        )
        self.db.create_milestone(milestone)
        return {"milestone": milestone.model_dump()}

    def format_status_report(self, project_id: str) -> str:
        ctx = self.get_project_context(project_id)
        if "error" in ctx:
            return ctx["error"]

        project = ctx["project"]
        summary = ctx["summary"]
        lines = [
            f"# Status Report: {project['name']}",
            "",
            f"**Description:** {project['description'] or 'N/A'}",
            f"**Tech Stack:** {', '.join(project['tech_stack']) or 'N/A'}",
            f"**Team:** {', '.join(project['team_members']) or 'N/A'}",
            "",
            "## Progress",
            f"- Tasks: {summary['task_count']} total",
            f"- Story Points: {summary['completed_story_points']}/{summary['total_story_points']} completed",
            f"- Blocked: {summary['blocked_count']}",
            "",
            "## Task Breakdown",
        ]
        for status, count in sorted(summary["status_counts"].items()):
            lines.append(f"- {status.replace('_', ' ').title()}: {count}")

        lines.extend(
            [
                "",
                "## Risks",
                f"- Open: {summary['open_risks']} ({summary['high_risks']} high/critical)",
            ]
        )
        for risk in ctx["risks"]:
            if risk["status"] == "open":
                lines.append(
                    f"  - [{risk['severity'].upper()}] {risk['title']}: {risk['description']}"
                )

        lines.extend(
            [
                "",
                "## Milestones",
                f"- {summary['milestones_completed']}/{summary['milestone_count']} completed",
            ]
        )
        for ms in ctx["milestones"]:
            status = "✓" if ms["completed"] else "○"
            target = ms.get("target_date") or "TBD"
            lines.append(f"  - {status} {ms['name']} (target: {target})")

        return "\n".join(lines)
