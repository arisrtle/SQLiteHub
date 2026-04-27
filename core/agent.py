from __future__ import annotations

import json
import logging
from typing import Callable, Optional


class Agent:
    def __init__(
        self,
        llm,
        skill_loader,
        tool_registry,
        max_iterations: int = 15,
        logger: logging.Logger | None = None,
    ):
        self.llm = llm
        self.skill_loader = skill_loader
        self.tool_registry = tool_registry
        self.max_iterations = max_iterations
        self.logger = logger or logging.getLogger("mini_agent")

    def run(
        self,
        user_text: str,
        image_paths: Optional[list[str]] = None,
        history: Optional[list[dict]] = None,
        on_step: Optional[Callable] = None,
    ) -> str:
        reply = ""
        for event in self.iter_run(
            user_text,
            image_paths=image_paths,
            history=history,
            on_step=on_step,
        ):
            if event["type"] == "final":
                reply = event["reply"]
        return reply

    def iter_run(
        self,
        user_text: str,
        image_paths: Optional[list[str]] = None,
        history: Optional[list[dict]] = None,
        on_step: Optional[Callable] = None,
    ):
        messages = list(history or [])
        messages.append(self.llm.build_user_message(user_text, image_paths))

        system = self._build_system_prompt()
        tools = self.tool_registry.get_openai_schemas()

        last_progress = "Just started execution."

        for index in range(self.max_iterations):
            self.logger.info("LLM round %s", index + 1)
            self.logger.debug("messages=%s", json.dumps(messages, ensure_ascii=False))

            response = self.llm.complete(system, messages, tools)

            if response["tool_calls"]:
                assistant_message = {
                    "role": "assistant",
                    "content": response["content"] or "",
                    "tool_calls": [],
                }

                for call in response["tool_calls"]:
                    assistant_message["tool_calls"].append(
                        {
                            "id": call["id"],
                            "type": "function",
                            "function": {
                                "name": call["name"],
                                "arguments": call["arguments"],
                            },
                        }
                    )

                messages.append(assistant_message)

                for call in response["tool_calls"]:
                    try:
                        args = json.loads(call["arguments"] or "{}")
                    except json.JSONDecodeError:
                        args = {}

                    call_event = {
                        "type": "tool_call",
                        "name": call["name"],
                        "args": args,
                        "id": call["id"],
                    }

                    self._emit(call_event, on_step)
                    yield call_event

                    result = self.tool_registry.execute(call["name"], call["arguments"])
                    last_progress = f"{call['name']} -> {result[:200]}"

                    result_event = {
                        "type": "tool_result",
                        "name": call["name"],
                        "result": result,
                        "id": call["id"],
                    }

                    self._emit(result_event, on_step)
                    yield result_event

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": result,
                        }
                    )

                continue

            reply = response["content"].strip()

            if not reply:
                reply = "Task completed, but the model did not return any text."

            final_event = {"type": "final", "reply": reply}
            self._emit(final_event, on_step)
            yield final_event
            return

        reply = (
            f"Task could not be completed within {self.max_iterations} iterations, "
            f"stopping. Last progress: {last_progress}"
        )

        final_event = {"type": "final", "reply": reply}
        self._emit(final_event, on_step)
        yield final_event

    def _emit(self, event: dict, on_step: Optional[Callable]) -> None:
        if on_step:
            on_step(event)

    def _build_system_prompt(self) -> str:
        return (
            "You are a task execution agent that uses tools and skills to help users.\n\n"
            "You have 4 built-in tools: read, write, bash, activate_skill.\n\n"
            "IMPORTANT: Before executing any specialized task, check if there is a relevant skill "
            "in the catalog below. If yes, use activate_skill(name) to load its full instructions. "
            "Do not guess — skills contain the exact commands and schemas you need.\n\n"
            f"{self.skill_loader.get_catalog_text()}\n\n"
            "Rules:\n"
            "- Refuse dangerous actions such as shutdown, reboot, disk formatting, or wiping disks\n"
            "- Only perform file deletion after the user has explicitly confirmed it in the current request\n"
            "- Always use activate_skill BEFORE running any skill-related bash commands\n"
            "- After activating a skill, follow its SKILL.md instructions exactly\n"
            "- Keep responses concise unless the user asks for detail"
        )
