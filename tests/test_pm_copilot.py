"""Tests for PM Copilot."""

import tempfile
from pathlib import Path

import pytest

from pm_copilot.models.entities import Project, Task, TaskPriority, TaskStatus
from pm_copilot.storage.database import Database
from pm_copilot.tools.pm_tools import PMTools


@pytest.fixture
def db():
    with tempfile.TemporaryDirectory() as tmp:
        database = Database(db_path=Path(tmp) / "test.db")
        yield database


@pytest.fixture
def tools(db):
    return PMTools(db)


def test_create_project_and_task(db):
    project = Project(name="Test Project", tech_stack=["Python"])
    db.create_project(project)

    task = Task(project_id=project.id, title="Setup CI", story_points=3)
    db.create_task(task)

    tasks = db.list_tasks(project.id)
    assert len(tasks) == 1
    assert tasks[0].title == "Setup CI"


def test_project_summary(db):
    project = Project(name="Summary Test")
    db.create_project(project)

    db.create_task(Task(project_id=project.id, title="Done task", status=TaskStatus.DONE, story_points=5))
    db.create_task(Task(project_id=project.id, title="Blocked task", status=TaskStatus.BLOCKED, story_points=3))

    summary = db.project_summary(project.id)
    assert summary["task_count"] == 2
    assert summary["blocked_count"] == 1
    assert summary["completed_story_points"] == 5


def test_pm_tools_create_tasks(tools, db):
    project = Project(name="Tools Test")
    db.create_project(project)

    result = tools.create_tasks(
        project_id=project.id,
        tasks=[
            {"title": "Task A", "priority": "high", "story_points": 5},
            {"title": "Task B", "priority": "low"},
        ],
    )
    assert result["created_count"] == 2
    assert len(db.list_tasks(project.id)) == 2


def test_status_report(tools, db):
    project = Project(name="Report Test", description="A test project")
    db.create_project(project)
    db.create_task(Task(project_id=project.id, title="Feature X", story_points=8))

    report = tools.format_status_report(project.id)
    assert "Report Test" in report
    assert "Feature X" not in report  # summary only, not individual tasks in header
    assert "Tasks: 1 total" in report


def test_update_task_status(tools, db):
    project = Project(name="Update Test")
    db.create_project(project)
    task = Task(project_id=project.id, title="Movable task")
    db.create_task(task)

    result = tools.update_task_status(task_id=task.id, status="in_progress")
    assert result["task"]["status"] == "in_progress"
