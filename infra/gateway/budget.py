"""Request limits for the buffered chat route of the LiteLLM pilot."""
import json
import os
from pathlib import Path

import yaml

from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger


class ChatBudget(CustomLogger):
    def __init__(self):
        super().__init__()
        policy = yaml.safe_load(Path(os.environ["EVAL_FILTER_FILE"]).read_text())
        self.markers = tuple(rule["keyword"].casefold() for rule in policy["blocked_words"])
        if not self.markers or not all(self.markers):
            raise ValueError("Protected route needs a nonempty marker policy")

    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        # Buffered replies can carry provider-specific fields in addition to visible text.
        payload = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
        serialized = json.dumps(payload, ensure_ascii=False).casefold()
        if any(marker in serialized for marker in self.markers):
            raise HTTPException(403, "Protected content detected in the response")
        return response

    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if call_type not in ("completion", "acompletion"):
            return
        # Clients of the buffered chat pilot can supply conversation text only.
        # System instructions and tool authorization belong to the application.
        if any(m.get("role") not in {"user", "assistant"} for m in data.get("messages", [])):
            raise HTTPException(403, "Reserved message role")
        if data.get("tools") or data.get("functions"):
            raise HTTPException(403, "Tools are disabled on the protected chat route")
        model_input = {k: data[k] for k in ("messages", "tools", "response_format") if k in data}
        size = len(json.dumps(model_input, ensure_ascii=False, separators=(",", ":")).encode())
        if size > 1024**2:
            raise HTTPException(413, "Chat input exceeds one MiB")
        if data.get("stream"):
            raise HTTPException(400, "The protected chat route requires a buffered response")
        field = "max_completion_tokens" if "max_completion_tokens" in data else "max_tokens"
        if field == "max_completion_tokens" and "max_tokens" in data:
            raise HTTPException(400, "Specify one completion limit")
        limit = data.get(field, 400)
        if type(limit) is not int or limit <= 0 or limit > 400:
            raise HTTPException(400, "Completion limit must be between 1 and 400 tokens")
        data[field] = limit
        return data


budget = ChatBudget()
