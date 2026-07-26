from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import structlog
import yaml

from core.exceptions import ModuleError
from core.types import ModuleConfig, TaskDef

if TYPE_CHECKING:
    from types import ModuleType

log = structlog.get_logger()

PROMPT_KEYS = {"router", "script_generator", "response_generator", "validator", "editor"}


class ModuleInfo:
    def __init__(
        self,
        config: ModuleConfig,
        prompts: dict[str, str],
        tools_module: ModuleType | None,
        actions_module: ModuleType | None,
    ) -> None:
        self.config = config
        self.prompts = prompts
        self.tools_module = tools_module
        self.actions_module = actions_module

    @property
    def name(self) -> str:
        return self.config.name

    @property
    def priority(self) -> int:
        return self.config.priority

    @property
    def tasks(self) -> list[TaskDef]:
        return self.config.tasks

    def get_prompt(self, prompt_type: str) -> str:
        prompt = self.prompts.get(prompt_type)
        if prompt is None:
            msg = f"Prompt '{prompt_type}' not found in module '{self.name}'"
            raise ModuleError(msg)
        return prompt


class ModuleRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, ModuleInfo] = {}

    def register(self, info: ModuleInfo) -> None:
        self._modules[info.name] = info

    def get_modules(self) -> list[ModuleInfo]:
        return sorted(self._modules.values(), key=lambda m: m.priority, reverse=True)

    def get_module(self, name: str) -> ModuleInfo | None:
        return self._modules.get(name)

    def get_prompt(self, module_name: str, prompt_type: str) -> str | None:
        module = self.get_module(module_name)
        if module is None:
            return None
        return module.get_prompt(prompt_type)


def load_modules(modules_dir: str | Path = "modules") -> ModuleRegistry:
    registry = ModuleRegistry()
    base_path = Path(modules_dir)

    if not base_path.exists():
        log.warning("modules.dir_not_found", path=str(base_path))
        return registry

    for module_path in sorted(base_path.iterdir()):
        if not module_path.is_dir():
            continue

        try:
            info = _load_single_module(module_path)
            registry.register(info)
            log.info("module.loaded", name=info.name, priority=info.priority)
        except ModuleError:
            log.exception("module.load_failed", path=str(module_path))

    log.info("modules.load_complete", count=len(registry.get_modules()))
    return registry


def _load_single_module(module_path: Path) -> ModuleInfo:
    config_path = module_path / "config.yaml"
    prompts_path = module_path / "prompts.yaml"

    if not config_path.exists():
        msg = f"Missing config.yaml in {module_path}"
        raise ModuleError(msg)

    config_data = _load_yaml(config_path)
    config = _validate_config(config_data)

    prompts = _load_prompts(prompts_path, module_path.name)

    tools_module = _import_module_file(module_path / "tools.py", f"{module_path.name}.tools")
    actions_module = _import_module_file(module_path / "actions.py", f"{module_path.name}.actions")

    return ModuleInfo(
        config=config,
        prompts=prompts,
        tools_module=tools_module,
        actions_module=actions_module,
    )


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        data: dict[str, Any] = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as e:
        msg = f"Failed to parse {path}: {e}"
        raise ModuleError(msg) from e
    else:
        return data


def _validate_config(data: dict[str, Any]) -> ModuleConfig:
    try:
        return ModuleConfig(**data)
    except Exception as e:
        msg = f"Invalid module config: {e}"
        raise ModuleError(msg) from e


def _load_prompts(prompts_path: Path, module_name: str) -> dict[str, str]:
    if not prompts_path.exists():
        log.warning("module.no_prompts", module=module_name)
        return {}

    prompts_data: dict[str, Any] = _load_yaml(prompts_path)

    missing = PROMPT_KEYS - set(prompts_data.keys())
    if missing:
        log.warning("module.missing_prompts", module=module_name, missing=sorted(missing))

    return {k: v for k, v in prompts_data.items() if isinstance(v, str)}


def _import_module_file(file_path: Path, module_name: str) -> ModuleType | None:
    if not file_path.exists():
        return None

    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        return None

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    return module
