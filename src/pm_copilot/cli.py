"""CLI entry point for PM Copilot."""

from datetime import date
from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from pm_copilot import __version__
from pm_copilot.agents.copilot import PMCopilot
from pm_copilot.config import settings
from pm_copilot.models.entities import Project, Task, TaskPriority, TaskStatus
from pm_copilot.storage.database import Database
from pm_copilot.tools.pm_tools import PMTools

app = typer.Typer(
    name="pm-copilot",
    help="AI Technical Project Manager Copilot",
    no_args_is_help=True,
)
project_app = typer.Typer(help="Manage projects")
task_app = typer.Typer(help="Manage tasks")
ai_app = typer.Typer(help="AI-powered PM assistance")

app.add_typer(project_app, name="project")
app.add_typer(task_app, name="task")
app.add_typer(ai_app, name="ai")

console = Console()
db = Database()
tools = PMTools(db)


def _require_project(project_id: str) -> Project:
    project = db.get_project(project_id)
    if not project:
        console.print(f"[red]Project not found:[/red] {project_id}")
        raise typer.Exit(1)
    return project


def _print_projects(projects: list[Project]) -> None:
    if not projects:
        console.print("[dim]No projects yet. Create one with: pm-copilot project create[/dim]")
        return
    table = Table(title="Projects")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Tech Stack")
    table.add_column("Team")
    for p in projects:
        table.add_row(
            p.id[:8] + "…",
            p.name,
            ", ".join(p.tech_stack) or "—",
            ", ".join(p.team_members) or "—",
        )
    console.print(table)
    console.print("[dim]Use full project ID with --project-id[/dim]")


def _print_tasks(project_id: str) -> None:
    tasks = db.list_tasks(project_id)
    if not tasks:
        console.print("[dim]No tasks yet.[/dim]")
        return
    table = Table(title="Tasks")
    table.add_column("ID", style="cyan")
    table.add_column("Title", style="bold")
    table.add_column("Status")
    table.add_column("Priority")
    table.add_column("Points")
    table.add_column("Assignee")
    for t in tasks:
        table.add_row(
            t.id[:8] + "…",
            t.title[:40],
            t.status.value,
            t.priority.value,
            str(t.story_points or "—"),
            t.assignee or "—",
        )
    console.print(table)


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", "-v", help="Show version"),
):
    if version:
        console.print(f"pm-copilot {__version__}")
        raise typer.Exit()


# --- Project commands ---

@project_app.command("create")
def project_create(
    name: str = typer.Argument(..., help="Project name"),
    description: str = typer.Option("", "--desc", "-d"),
    tech_stack: str = typer.Option("", "--stack", "-s", help="Comma-separated tech stack"),
    team: str = typer.Option("", "--team", "-t", help="Comma-separated team members"),
):
    """Create a new project."""
    project = Project(
        name=name,
        description=description,
        tech_stack=[s.strip() for s in tech_stack.split(",") if s.strip()],
        team_members=[m.strip() for m in team.split(",") if m.strip()],
    )
    db.create_project(project)
    console.print(Panel(
        f"[green]Project created[/green]\n\n"
        f"ID: [cyan]{project.id}[/cyan]\n"
        f"Name: {project.name}",
        title="Success",
    ))


@project_app.command("list")
def project_list():
    """List all projects."""
    _print_projects(db.list_projects())


@project_app.command("show")
def project_show(project_id: str = typer.Argument(..., help="Project ID")):
    """Show project details and summary."""
    project = _require_project(project_id)
    summary = db.project_summary(project_id)
    console.print(Panel(
        f"[bold]{project.name}[/bold]\n"
        f"{project.description or 'No description'}\n\n"
        f"Tech: {', '.join(project.tech_stack) or '—'}\n"
        f"Team: {', '.join(project.team_members) or '—'}\n\n"
        f"Tasks: {summary['task_count']} | "
        f"Blocked: {summary['blocked_count']} | "
        f"Open risks: {summary['open_risks']}",
        title=f"Project {project.id[:8]}…",
    ))
    _print_tasks(project_id)


# --- Task commands ---

@task_app.command("add")
def task_add(
    project_id: str = typer.Argument(..., help="Project ID"),
    title: str = typer.Argument(..., help="Task title"),
    description: str = typer.Option("", "--desc", "-d"),
    priority: TaskPriority = typer.Option(TaskPriority.MEDIUM, "--priority", "-p"),
    points: Optional[int] = typer.Option(None, "--points"),
    assignee: Optional[str] = typer.Option(None, "--assignee", "-a"),
    epic: Optional[str] = typer.Option(None, "--epic"),
):
    """Add a task to a project."""
    _require_project(project_id)
    task = Task(
        project_id=project_id,
        title=title,
        description=description,
        priority=priority,
        story_points=points,
        assignee=assignee,
        epic=epic,
    )
    db.create_task(task)
    console.print(f"[green]Task created:[/green] {task.title} ({task.id[:8]}…)")


@task_app.command("list")
def task_list(project_id: str = typer.Argument(..., help="Project ID")):
    """List tasks for a project."""
    _require_project(project_id)
    _print_tasks(project_id)


@task_app.command("update")
def task_update(
    task_id: str = typer.Argument(..., help="Task ID"),
    status: Optional[TaskStatus] = typer.Option(None, "--status", "-s"),
    priority: Optional[TaskPriority] = typer.Option(None, "--priority", "-p"),
    assignee: Optional[str] = typer.Option(None, "--assignee", "-a"),
):
    """Update a task."""
    task = db.get_task(task_id)
    if not task:
        console.print(f"[red]Task not found:[/red] {task_id}")
        raise typer.Exit(1)
    if status:
        task.status = status
    if priority:
        task.priority = priority
    if assignee:
        task.assignee = assignee
    db.update_task(task)
    console.print(f"[green]Task updated:[/green] {task.title} → {task.status.value}")


# --- AI commands ---

@ai_app.command("chat")
def ai_chat(
    project_id: str = typer.Argument(..., help="Project ID"),
    message: str = typer.Argument(..., help="Your message to the copilot"),
):
    """Chat with the AI PM copilot."""
    _require_project(project_id)
    copilot = PMCopilot(project_id=project_id, tools=tools)
    with console.status("[bold green]Thinking…"):
        response = copilot.chat(message)
    console.print(Panel(Markdown(response), title="PM Copilot", border_style="green"))


@ai_app.command("breakdown")
def ai_breakdown(
    project_id: str = typer.Argument(..., help="Project ID"),
    feature: str = typer.Argument(..., help="Feature to break down"),
):
    """AI: Break a feature into tasks."""
    _require_project(project_id)
    copilot = PMCopilot(project_id=project_id, tools=tools)
    with console.status("[bold green]Breaking down feature…"):
        response = copilot.breakdown_feature(feature)
    console.print(Panel(Markdown(response), title="Work Breakdown", border_style="blue"))


@ai_app.command("sprint")
def ai_sprint(
    project_id: str = typer.Argument(..., help="Project ID"),
    name: str = typer.Argument(..., help="Sprint name"),
    capacity: int = typer.Option(40, "--capacity", "-c", help="Story point capacity"),
):
    """AI: Plan a sprint."""
    _require_project(project_id)
    copilot = PMCopilot(project_id=project_id, tools=tools)
    with console.status("[bold green]Planning sprint…"):
        response = copilot.plan_sprint(name, capacity)
    console.print(Panel(Markdown(response), title="Sprint Plan", border_style="magenta"))


@ai_app.command("risks")
def ai_risks(project_id: str = typer.Argument(..., help="Project ID")):
    """AI: Assess and log project risks."""
    _require_project(project_id)
    copilot = PMCopilot(project_id=project_id, tools=tools)
    with console.status("[bold green]Assessing risks…"):
        response = copilot.assess_risks()
    console.print(Panel(Markdown(response), title="Risk Assessment", border_style="red"))


@app.command("report")
def status_report(project_id: str = typer.Argument(..., help="Project ID")):
    """Generate a project status report."""
    _require_project(project_id)
    report = tools.format_status_report(project_id)
    console.print(Panel(Markdown(report), title="Status Report", border_style="cyan"))


@app.command("chat")
def interactive_chat(
    project_id: str = typer.Argument(..., help="Project ID"),
):
    """Start an interactive chat session with the PM copilot."""
    project = _require_project(project_id)
    copilot = PMCopilot(project_id=project_id, tools=tools)

    console.print(Panel(
        f"Interactive PM Copilot — [bold]{project.name}[/bold]\n"
        "Type your message and press Enter. Commands: /reset, /report, /quit",
        border_style="green",
    ))

    while True:
        try:
            user_input = console.input("[bold cyan]You:[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not user_input:
            continue
        if user_input in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye![/dim]")
            break
        if user_input == "/reset":
            copilot.reset_conversation()
            console.print("[dim]Conversation reset.[/dim]")
            continue
        if user_input == "/report":
            report = tools.format_status_report(project_id)
            console.print(Panel(Markdown(report), title="Status Report"))
            continue

        with console.status("[bold green]Thinking…"):
            response = copilot.chat(user_input)
        console.print(Panel(Markdown(response), title="PM Copilot", border_style="green"))


@app.command("init")
def init_project():
    """Initialize PM Copilot (create data directory)."""
    settings.pm_copilot_data_dir.mkdir(parents=True, exist_ok=True)
    db  # triggers schema init
    console.print(Panel(
        f"[green]PM Copilot initialized[/green]\n\n"
        f"Data directory: [cyan]{settings.pm_copilot_data_dir}[/cyan]\n"
        f"Database: [cyan]{settings.db_path}[/cyan]\n\n"
        "Next steps:\n"
        "1. Copy .env.example to .env and set OPENAI_API_KEY\n"
        "2. Run: pm-copilot project create \"My Project\"\n"
        "3. Run: pm-copilot chat <project-id>",
        title="Setup",
    ))


@app.command("demo")
def load_demo():
    """Load a demo project with sample data."""
    project = Project(
        name="E-Commerce Platform v2",
        description="Rebuild checkout and payment services with microservices architecture",
        tech_stack=["Python", "FastAPI", "PostgreSQL", "React", "Kubernetes"],
        team_members=["Alice (Backend)", "Bob (Frontend)", "Carol (DevOps)", "Dave (QA)"],
    )
    db.create_project(project)

    sample_tasks = [
        ("Design payment service API", "Define REST endpoints for payment processing", TaskPriority.HIGH, 5, "Alice (Backend)", "Payments"),
        ("Implement Stripe integration", "Add Stripe SDK and webhook handlers", TaskPriority.HIGH, 8, "Alice (Backend)", "Payments"),
        ("Build checkout UI components", "Cart summary, payment form, confirmation page", TaskPriority.HIGH, 8, "Bob (Frontend)", "Checkout"),
        ("Set up CI/CD pipeline", "GitHub Actions for build, test, deploy to staging", TaskPriority.MEDIUM, 5, "Carol (DevOps)", "Infrastructure"),
        ("Write E2E checkout tests", "Playwright tests for full checkout flow", TaskPriority.MEDIUM, 5, "Dave (QA)", "Testing"),
        ("Database migration scripts", "Migrate order schema to new payment tables", TaskPriority.HIGH, 3, "Alice (Backend)", "Payments"),
        ("API rate limiting", "Add rate limiting middleware to payment endpoints", TaskPriority.LOW, 3, "Alice (Backend)", "Security"),
        ("Performance benchmarking", "Load test checkout under 1000 concurrent users", TaskPriority.MEDIUM, 5, "Dave (QA)", "Testing"),
    ]

    for title, desc, priority, points, assignee, epic in sample_tasks:
        status = TaskStatus.IN_PROGRESS if "Implement" in title else TaskStatus.TODO
        db.create_task(Task(
            project_id=project.id,
            title=title,
            description=desc,
            priority=priority,
            story_points=points,
            assignee=assignee,
            epic=epic,
            status=status,
        ))

    from pm_copilot.models.entities import Risk, RiskSeverity, Sprint

    db.create_sprint(Sprint(
        project_id=project.id,
        name="Sprint 1 - Payments MVP",
        goal="Deliver working payment service with Stripe integration",
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 14),
    ))

    db.create_risk(Risk(
        project_id=project.id,
        title="Stripe API version deprecation",
        description="Current Stripe API version sunsets in Q3 2026",
        severity=RiskSeverity.MEDIUM,
        mitigation="Pin to latest stable version and schedule upgrade sprint",
        owner="Alice (Backend)",
    ))

    console.print(Panel(
        f"[green]Demo project loaded[/green]\n\n"
        f"ID: [cyan]{project.id}[/cyan]\n"
        f"Name: {project.name}\n"
        f"Tasks: {len(sample_tasks)}\n\n"
        f"Try:\n"
        f"  pm-copilot project show {project.id}\n"
        f"  pm-copilot report {project.id}\n"
        f"  pm-copilot chat {project.id}",
        title="Demo Ready",
    ))


if __name__ == "__main__":
    app()
