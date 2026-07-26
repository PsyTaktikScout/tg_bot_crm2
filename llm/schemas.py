from pydantic import BaseModel


class LLMMessage(BaseModel):
    role: str
    content: str


class ToolCall(BaseModel):
    id: str
    function: dict[str, object]


class ToolDef(BaseModel):
    name: str
    description: str
    parameters: dict[str, object]


class LLMUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class LLMResponse(BaseModel):
    content: str
    tool_calls: list[ToolCall] = []
    usage: LLMUsage | None = None
    model: str = ""
    finish_reason: str = ""
