import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from pm_copilot.config import settings
from pm_copilot.models.entities import (
    Milestone,
    Project,
    Risk,
    RiskSeverity,
    RiskStatus,
    Sprint,
    Task,
    TaskPriority,
    TaskStatus,
)


def _serialize(obj: Any) -> str:
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    return json.dumps(obj)


def _deserialize_list(value: Optional[str]) -> list:
    if not value:
        return []
    return json.loads(value)


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return date.fromisoformat(value)


def _parse_datetime(value: Optional[str]) -> datetime:
    if not value:
        return datetime.utcnow()
    return datetime.fromisoformat(value)


class Database:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or settings.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    tech_stack TEXT,
                    team_members TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    status TEXT,
                    priority TEXT,
                    assignee TEXT,
                    story_points INTEGER,
                    sprint_id TEXT,
                    epic TEXT,
                    tags TEXT,
                    due_date TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                );
                CREATE TABLE IF NOT EXISTS sprints (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    goal TEXT,
                    start_date TEXT,
                    end_date TEXT,
                    created_at TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                );
                CREATE TABLE IF NOT EXISTS milestones (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT,
                    target_date TEXT,
                    completed INTEGER,
                    created_at TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                );
                CREATE TABLE IF NOT EXISTS risks (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    severity TEXT,
                    status TEXT,
                    mitigation TEXT,
                    owner TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                );
                """
            )

    # --- Projects ---

    def create_project(self, project: Project) -> Project:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO projects (id, name, description, tech_stack, team_members, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project.id,
                    project.name,
                    project.description,
                    json.dumps(project.tech_stack),
                    json.dumps(project.team_members),
                    project.created_at.isoformat(),
                    project.updated_at.isoformat(),
                ),
            )
        return project

    def get_project(self, project_id: str) -> Optional[Project]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        return self._row_to_project(row) if row else None

    def list_projects(self) -> list[Project]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [self._row_to_project(r) for r in rows]

    def update_project(self, project: Project) -> Project:
        project.updated_at = datetime.utcnow()
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE projects SET name=?, description=?, tech_stack=?, team_members=?, updated_at=?
                WHERE id=?
                """,
                (
                    project.name,
                    project.description,
                    json.dumps(project.tech_stack),
                    json.dumps(project.team_members),
                    project.updated_at.isoformat(),
                    project.id,
                ),
            )
        return project

    def _row_to_project(self, row: sqlite3.Row) -> Project:
        return Project(
            id=row["id"],
            name=row["name"],
            description=row["description"] or "",
            tech_stack=_deserialize_list(row["tech_stack"]),
            team_members=_deserialize_list(row["team_members"]),
            created_at=_parse_datetime(row["created_at"]),
            updated_at=_parse_datetime(row["updated_at"]),
        )

    # --- Tasks ---

    def create_task(self, task: Task) -> Task:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO tasks (id, project_id, title, description, status, priority,
                    assignee, story_points, sprint_id, epic, tags, due_date, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._task_params(task),
            )
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row) if row else None

    def list_tasks(
        self,
        project_id: str,
        status: Optional[TaskStatus] = None,
        sprint_id: Optional[str] = None,
    ) -> list[Task]:
        query = "SELECT * FROM tasks WHERE project_id = ?"
        params: list[Any] = [project_id]
        if status:
            query += " AND status = ?"
            params.append(status.value)
        if sprint_id:
            query += " AND sprint_id = ?"
            params.append(sprint_id)
        query += " ORDER BY priority DESC, created_at ASC"
        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_task(r) for r in rows]

    def update_task(self, task: Task) -> Task:
        task.updated_at = datetime.utcnow()
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE tasks SET title=?, description=?, status=?, priority=?, assignee=?,
                    story_points=?, sprint_id=?, epic=?, tags=?, due_date=?, updated_at=?
                WHERE id=?
                """,
                (
                    task.title,
                    task.description,
                    task.status.value,
                    task.priority.value,
                    task.assignee,
                    task.story_points,
                    task.sprint_id,
                    task.epic,
                    json.dumps(task.tags),
                    task.due_date.isoformat() if task.due_date else None,
                    task.updated_at.isoformat(),
                    task.id,
                ),
            )
        return task

    def delete_task(self, task_id: str) -> bool:
        with self._conn() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount > 0

    def _task_params(self, task: Task) -> tuple:
        return (
            task.id,
            task.project_id,
            task.title,
            task.description,
            task.status.value,
            task.priority.value,
            task.assignee,
            task.story_points,
            task.sprint_id,
            task.epic,
            json.dumps(task.tags),
            task.due_date.isoformat() if task.due_date else None,
            task.created_at.isoformat(),
            task.updated_at.isoformat(),
        )

    def _row_to_task(self, row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"],
            description=row["description"] or "",
            status=TaskStatus(row["status"]),
            priority=TaskPriority(row["priority"]),
            assignee=row["assignee"],
            story_points=row["story_points"],
            sprint_id=row["sprint_id"],
            epic=row["epic"],
            tags=_deserialize_list(row["tags"]),
            due_date=_parse_date(row["due_date"]),
            created_at=_parse_datetime(row["created_at"]),
            updated_at=_parse_datetime(row["updated_at"]),
        )

    # --- Sprints ---

    def create_sprint(self, sprint: Sprint) -> Sprint:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO sprints (id, project_id, name, goal, start_date, end_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sprint.id,
                    sprint.project_id,
                    sprint.name,
                    sprint.goal,
                    sprint.start_date.isoformat() if sprint.start_date else None,
                    sprint.end_date.isoformat() if sprint.end_date else None,
                    sprint.created_at.isoformat(),
                ),
            )
        return sprint

    def list_sprints(self, project_id: str) -> list[Sprint]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM sprints WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [self._row_to_sprint(r) for r in rows]

    def _row_to_sprint(self, row: sqlite3.Row) -> Sprint:
        return Sprint(
            id=row["id"],
            project_id=row["project_id"],
            name=row["name"],
            goal=row["goal"] or "",
            start_date=_parse_date(row["start_date"]),
            end_date=_parse_date(row["end_date"]),
            created_at=_parse_datetime(row["created_at"]),
        )

    # --- Milestones ---

    def create_milestone(self, milestone: Milestone) -> Milestone:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO milestones (id, project_id, name, description, target_date, completed, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    milestone.id,
                    milestone.project_id,
                    milestone.name,
                    milestone.description,
                    milestone.target_date.isoformat() if milestone.target_date else None,
                    int(milestone.completed),
                    milestone.created_at.isoformat(),
                ),
            )
        return milestone

    def list_milestones(self, project_id: str) -> list[Milestone]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM milestones WHERE project_id = ? ORDER BY target_date ASC",
                (project_id,),
            ).fetchall()
        return [self._row_to_milestone(r) for r in rows]

    def _row_to_milestone(self, row: sqlite3.Row) -> Milestone:
        return Milestone(
            id=row["id"],
            project_id=row["project_id"],
            name=row["name"],
            description=row["description"] or "",
            target_date=_parse_date(row["target_date"]),
            completed=bool(row["completed"]),
            created_at=_parse_datetime(row["created_at"]),
        )

    # --- Risks ---

    def create_risk(self, risk: Risk) -> Risk:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO risks (id, project_id, title, description, severity, status,
                    mitigation, owner, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    risk.id,
                    risk.project_id,
                    risk.title,
                    risk.description,
                    risk.severity.value,
                    risk.status.value,
                    risk.mitigation,
                    risk.owner,
                    risk.created_at.isoformat(),
                    risk.updated_at.isoformat(),
                ),
            )
        return risk

    def list_risks(self, project_id: str) -> list[Risk]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM risks WHERE project_id = ? ORDER BY severity DESC",
                (project_id,),
            ).fetchall()
        return [self._row_to_risk(r) for r in rows]

    def _row_to_risk(self, row: sqlite3.Row) -> Risk:
        return Risk(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"],
            description=row["description"] or "",
            severity=RiskSeverity(row["severity"]),
            status=RiskStatus(row["status"]),
            mitigation=row["mitigation"] or "",
            owner=row["owner"],
            created_at=_parse_datetime(row["created_at"]),
            updated_at=_parse_datetime(row["updated_at"]),
        )

    # --- Aggregates ---

    def project_summary(self, project_id: str) -> dict:
        tasks = self.list_tasks(project_id)
        risks = self.list_risks(project_id)
        sprints = self.list_sprints(project_id)
        milestones = self.list_milestones(project_id)

        status_counts: dict[str, int] = {}
        for task in tasks:
            status_counts[task.status.value] = status_counts.get(task.status.value, 0) + 1

        total_points = sum(t.story_points or 0 for t in tasks)
        done_points = sum(
            t.story_points or 0 for t in tasks if t.status == TaskStatus.DONE
        )

        return {
            "task_count": len(tasks),
            "status_counts": status_counts,
            "blocked_count": status_counts.get(TaskStatus.BLOCKED.value, 0),
            "total_story_points": total_points,
            "completed_story_points": done_points,
            "open_risks": len([r for r in risks if r.status == RiskStatus.OPEN]),
            "high_risks": len(
                [r for r in risks if r.severity in (RiskSeverity.HIGH, RiskSeverity.CRITICAL)]
            ),
            "sprint_count": len(sprints),
            "milestone_count": len(milestones),
            "milestones_completed": len([m for m in milestones if m.completed]),
        }
