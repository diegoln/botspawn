"""The shared finding format (docs/architecture.md, "The shared finding format").

A finding is what every check returns. `__str__` is the one line the proposer
reads; `location` is for tests, reports and viewers and is never printed there.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Route = Literal["designer", "description", "program", "module_author", "report"]

# Codes that do not take their prefix's default route.
_MODULE_AUTHOR_CODES = {"DESIGN_CHECK_FAILED", "GEAR_MESH_DISTANCE"}
_PER_FINDING_ROUTE = {"GEOM_COLLISION"}  # route set on each finding; default if unset

_PREFIX_ROUTES: list[tuple[str, Route]] = [
    ("DESC_", "description"),
    ("PROG_", "program"),
    ("SIM_LOOKS_OFF", "report"),
    ("FORM_SILHOUETTE", "report"),
]


def default_route(code: str) -> Route:
    """The route a finding takes when it does not set one."""
    if code in _MODULE_AUTHOR_CODES:
        return "module_author"
    if code.startswith("GEOM_") and code not in _PER_FINDING_ROUTE:
        return "module_author"
    for prefix, route in _PREFIX_ROUTES:
        if code.startswith(prefix):
            return route
    return "designer"


class HoleRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part: str  # "<instance>/<part>"
    number: int  # 1-based, in the part's canonical connector order


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instances: list[str] = Field(default_factory=list)
    parts: list[str] = Field(default_factory=list)
    holes: list[HoleRef] = Field(default_factory=list)
    at_ldu: tuple[float, float, float] | None = None


class ValidationError(BaseModel):
    """One finding. New fields all have defaults, so old trace lines load."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    module: str | None = Field(default=None, description="Offending ModuleInstance.id")
    hint: str | None = Field(default=None, description="What the proposer should change")
    severity: str = Field(default="error", description="error | warning")
    stage: str = "designer"
    route: Route | None = Field(default=None, description="None means the default for the code")
    evidence: list[str] = Field(default_factory=list)
    location: Location | None = None

    @property
    def effective_route(self) -> Route:
        return self.route if self.route is not None else default_route(self.code)

    def __str__(self) -> str:  # LLM-facing one-liner
        where = f" [{self.module}]" if self.module else ""
        hint = f" -> {self.hint}" if self.hint else ""
        return f"{self.severity.upper()} {self.code}{where}: {self.message}{hint}"


Finding = ValidationError

CheckStatus = Literal["ran", "failed", "skipped"]


class CheckRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: CheckStatus
