import json
from typing import Any, Optional

from openai import OpenAI

from pm_copilot.config import settings
from pm_copilot.tools.pm_tools import PMTools, TOOL_DEFINITIONS

SYSTEM_PROMPT = """You are an expert AI Technical Project Manager Copilot. You help engineering teams plan, track, and deliver software projects.

Your capabilities:
- Break down features/epics into actionable tasks with story points and priorities
- Plan sprints and assign work based on team capacity
- Identify technical and delivery risks with mitigation strategies
- Generate status reports for stakeholders
- Advise on agile best practices, estimation, and dependency management
- Help unblock teams and prioritize backlog items

Guidelines:
- Be concise, actionable, and data-driven
- When project context is available, reference actual tasks, risks, and metrics
- Use tools to read project state and create tasks/risks/sprints when the user asks you to plan or update the project
- For status reports, summarize progress, blockers, risks, and next steps
- Estimate story points using modified Fibonacci (1, 2, 3, 5, 8, 13)
- Flag technical debt, scope creep, and dependency risks proactively

Always tailor advice to the specific tech stack and team context when provided."""


class PMCopilot:
    def __init__(
        self,
        project_id: Optional[str] = None,
        tools: Optional[PMTools] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.project_id = project_id
        self.tools = tools or PMTools()
        self.model = model or settings.openai_model
        self.client = OpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.history: list[dict[str, Any]] = []

    def _build_system_message(self) -> str:
        prompt = SYSTEM_PROMPT
        if self.project_id:
            ctx = self.tools.get_project_context(self.project_id)
            if "error" not in ctx:
                prompt += f"\n\n## Active Project Context\n```json\n{json.dumps(ctx, default=str, indent=2)}\n```"
        return prompt

    def chat(self, message: str, max_tool_rounds: int = 5) -> str:
        if not settings.openai_api_key and not self.client.api_key:
            return self._offline_response(message)

        self.history.append({"role": "user", "content": message})
        messages = [
            {"role": "system", "content": self._build_system_message()},
            *self.history,
        ]

        for _ in range(max_tool_rounds):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            choice = response.choices[0]
            assistant_msg = choice.message

            if assistant_msg.tool_calls:
                messages.append(assistant_msg.model_dump())
                for tool_call in assistant_msg.tool_calls:
                    args = json.loads(tool_call.function.arguments)
                    result = self.tools.execute(tool_call.function.name, args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": result,
                        }
                    )
            else:
                content = assistant_msg.content or ""
                self.history.append({"role": "assistant", "content": content})
                return content

        return "I reached the tool call limit. Please try a simpler request."

    def _offline_response(self, message: str) -> str:
        """Fallback when no API key is configured."""
        lower = message.lower()
        if self.project_id:
            if "status" in lower or "report" in lower:
                return self.tools.format_status_report(self.project_id)
            ctx = self.tools.get_project_context(self.project_id)
            if "error" not in ctx:
                summary = ctx["summary"]
                return (
                    f"**Offline mode** (set OPENAI_API_KEY for full AI capabilities)\n\n"
                    f"Project: {ctx['project']['name']}\n"
                    f"Tasks: {summary['task_count']} | "
                    f"Blocked: {summary['blocked_count']} | "
                    f"Open risks: {summary['open_risks']}\n\n"
                    f"Use `pm-copilot report` for a full status report, "
                    f"or set your API key to chat with the AI copilot."
                )
        return (
            "**Offline mode** — No OPENAI_API_KEY configured.\n\n"
            "Set your API key in `.env` or environment to enable AI chat.\n"
            "You can still manage projects with CLI commands:\n"
            "- `pm-copilot project create`\n"
            "- `pm-copilot task add`\n"
            "- `pm-copilot report`\n"
            "- `pm-copilot chat` (with API key)"
        )

    def reset_conversation(self) -> None:
        self.history.clear()

    def breakdown_feature(self, feature: str) -> str:
        return self.chat(
            f"Break down this feature into actionable development tasks with "
            f"story points, priorities, and acceptance criteria. Create the tasks "
            f"using your tools.\n\nFeature: {feature}"
        )

    def plan_sprint(self, sprint_name: str, capacity_points: int = 40) -> str:
        return self.chat(
            f"Plan sprint '{sprint_name}' with team capacity of {capacity_points} "
            f"story points. Review the backlog, select appropriate tasks, create the "
            f"sprint, and explain your rationale."
        )

    def assess_risks(self) -> str:
        return self.chat(
            "Analyze the current project state. Identify delivery and technical risks, "
            "log them using your tools, and recommend mitigations."
        )

    def generate_status_report(self) -> str:
        if self.project_id:
            return self.tools.format_status_report(self.project_id)
        return self.chat(
            "Generate a stakeholder-ready status report covering progress, "
            "blockers, risks, and next steps."
        )
