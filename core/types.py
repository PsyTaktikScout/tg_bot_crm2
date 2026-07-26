from pydantic import BaseModel


class CompanyInfo(BaseModel):
    name: str
    description: str
    tone: str


class RequiredField(BaseModel):
    name: str
    description: str = ""
    ask: str = ""


class TaskDef(BaseModel):
    id: str
    name: str
    required_fields: list[RequiredField]


class ModuleConfig(BaseModel):
    name: str
    priority: int = 0
    max_validation_attempts: int = 3
    tasks: list[TaskDef]


class RouterResult(BaseModel):
    language: str = ""
    active_block: str = ""
    tasks: list[str] = []
    filled_fields: dict[str, str] = {}
    client_info: str = ""


class DialogContext(BaseModel):
    user_id: int
    history: list[dict[str, str]] = []
    active_module: str = ""
    active_tasks: list[str] = []
    collected_info: dict[str, str] = {}
    action_results: list[str] = []
    validation_attempts: int = 0
    module_name: str = ""
