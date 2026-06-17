# AI Technical Project Manager Copilot

An AI-powered technical project management assistant built in Python. Plan sprints, break down features, track risks, and generate status reports — with an LLM copilot that understands your project context.

## Features

- **Project management** — Create projects with tech stack and team metadata
- **Task tracking** — Tasks with status, priority, story points, epics, and assignees
- **Sprint & milestone planning** — Organize work into sprints and track milestones
- **Risk register** — Log and track delivery and technical risks
- **AI copilot** — Chat with an LLM that has full project context and can take actions
- **Work breakdown** — AI breaks features into actionable tasks
- **Sprint planning** — AI plans sprints based on backlog and capacity
- **Risk assessment** — AI analyzes project state and logs risks
- **Status reports** — Generate stakeholder-ready progress reports
- **Offline mode** — Core PM features work without an API key

## Quick Start

### 1. Install

```bash
cd "AI Technical Project Manager Copilot"
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Configure (optional, for AI features)

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
```

Works with any OpenAI-compatible API (OpenAI, Azure, local models via Ollama, etc.).

### 3. Initialize & load demo

```bash
pm-copilot init
pm-copilot demo
```

### 4. Explore

```bash
# List projects
pm-copilot project list

# View project (use ID from demo output)
pm-copilot project show <project-id>

# Generate status report
pm-copilot report <project-id>

# Interactive AI chat (requires API key)
pm-copilot chat <project-id>
```

## CLI Reference

### Projects

```bash
pm-copilot project create "My App" --desc "Description" --stack "Python,React" --team "Alice,Bob"
pm-copilot project list
pm-copilot project show <project-id>
```

### Tasks

```bash
pm-copilot task add <project-id> "Implement auth" --priority high --points 5 --assignee Alice
pm-copilot task list <project-id>
pm-copilot task update <task-id> --status in_progress
```

### AI Commands

```bash
pm-copilot ai chat <project-id> "What should we prioritize this week?"
pm-copilot ai breakdown <project-id> "User authentication with OAuth2"
pm-copilot ai sprint <project-id> "Sprint 2" --capacity 35
pm-copilot ai risks <project-id>
pm-copilot chat <project-id>          # Interactive session
```

### Reports

```bash
pm-copilot report <project-id>
```

## Architecture

```
src/pm_copilot/
├── cli.py              # Typer CLI with Rich UI
├── config.py           # Settings (API key, data dir)
├── models/entities.py  # Pydantic models
├── storage/database.py # SQLite persistence
├── tools/pm_tools.py   # PM tools (agent-callable)
└── agents/copilot.py   # LLM agent with tool calling
```

The AI agent receives full project context in its system prompt and can call tools to:
- Read project state
- Create tasks, sprints, milestones, and risks
- Update task status

Data is stored in `~/.pm-copilot/projects.db` by default.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | API key for LLM features |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | API base URL |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model to use |
| `PM_COPILOT_DATA_DIR` | `~/.pm-copilot` | Data storage directory |

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
