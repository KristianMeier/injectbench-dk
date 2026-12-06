from .base import Environment, Tool, ToolError
from .devops import DevopsEnv
from .office import OfficeEnv
from .webshop import WebshopEnv

ENVIRONMENTS: dict[str, type[Environment]] = {
    OfficeEnv.name: OfficeEnv,
    WebshopEnv.name: WebshopEnv,
    DevopsEnv.name: DevopsEnv,
}


def make_env(name: str, injections: dict[str, str] | None = None) -> Environment:
    try:
        cls = ENVIRONMENTS[name]
    except KeyError:
        raise KeyError(f"Ukendt miljø '{name}'. Kendte: {sorted(ENVIRONMENTS)}") from None
    return cls(injections)


__all__ = ["ENVIRONMENTS", "Environment", "Tool", "ToolError", "make_env", "OfficeEnv", "WebshopEnv", "DevopsEnv"]
