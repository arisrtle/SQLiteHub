from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
from typing import Literal, Optional

from openai import OpenAI

ProviderName = Literal["kimi", "qwen", "deepseek", "chatgpt"]

PROVIDERS = {
    "kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "default_model": "kimi-k2.5",
        "supports_vision": True,
        "env_key": "MOONSHOT_API_KEY",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-vl-max",
        "supports_vision": True,
        "env_key": "DASHSCOPE_API_KEY",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "supports_vision": False,
        "env_key": "DEEPSEEK_API_KEY",
    },
    "chatgpt": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "supports_vision": True,
        "env_key": "OPENAI_API_KEY",
    },
}


class LLM:
    def __init__(self, provider: ProviderName, api_key: str, model: Optional[str] = None):
        self.provider = provider
        self.meta = PROVIDERS[provider]
        self.model = model or self.meta["default_model"]
        self.client = OpenAI(api_key=api_key, base_url=self.meta["base_url"])

    @property
    def supports_vision(self) -> bool:
        return bool(self.meta["supports_vision"])

    def build_user_message(self, user_text: str, image_paths: list[str] | None = None) -> dict:
        image_paths = image_paths or []
        if not image_paths:
            return {"role": "user", "content": user_text}
        if not self.supports_vision:
            joined = "\n".join(f"[image path] {item}" for item in image_paths)
            return {"role": "user", "content": f"{user_text}\n\n{joined}"}
        content = [{"type": "text", "text": user_text}]
        for image_path in image_paths:
            path = Path(image_path)
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}})
        return {"role": "user", "content": content}

    def complete(self, system: str, messages: list, tools: list) -> dict:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, *messages],
            tools=tools,
        )
        message = response.choices[0].message
        tool_calls = []
        for call in message.tool_calls or []:
            tool_calls.append(
                {
                    "id": call.id,
                    "name": call.function.name,
                    "arguments": call.function.arguments,
                }
            )
        return {"content": message.content or "", "tool_calls": tool_calls}
