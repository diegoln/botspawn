"""The shared finding format (docs/architecture.md, "The shared finding format").

A finding is what every check returns. `__str__` is the one line the proposer
reads; `location` is for tests, reports and viewers and is never printed there.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer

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


class _Lean(BaseModel):
    """Leaves step 2's fields out of a dump while they hold their defaults,
    so step 1's outputs keep their bytes (docs/design/02-legs.md, "Byte
    identity") and old readers see what they saw before."""

    LEAN_FIELDS: ClassVar[frozenset[str]] = frozenset()

    @model_serializer(mode="wrap")
    def _leave_out_defaults(self, handler: Any) -> Any:
        data = handler(self)
        if not isinstance(data, dict):
            return data
        fields = type(self).model_fields
        for name in self.LEAN_FIELDS:
            if name in data and getattr(self, name) == fields[name].get_default(call_default_factory=True):
                del data[name]
        return data

    def uses_lean_fields(self) -> bool:
        """True when any step-2 field, here or in a nested model, is set."""
        fields = type(self).model_fields
        if any(getattr(self, n) != fields[n].get_default(call_default_factory=True) for n in self.LEAN_FIELDS):
            return True
        for name in fields:
            value = getattr(self, name)
            items = value if isinstance(value, list) else [value]
            if any(isinstance(v, _Lean) and v.uses_lean_fields() for v in items):
                return True
        return False


class HoleRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part: str  # "<instance>/<part>"
    number: int  # 1-based, in the part's canonical connector order


class Location(_Lean):
    model_config = ConfigDict(extra="forbid")
    LEAN_FIELDS: ClassVar[frozenset[str]] = frozenset({"phase_deg", "side_phase_deg"})

    instances: list[str] = Field(default_factory=list)
    parts: list[str] = Field(default_factory=list)
    holes: list[HoleRef] = Field(default_factory=list)
    at_ldu: tuple[float, float, float] | None = None
    phase_deg: float | None = Field(default=None, description="Left crank angle where it happens")
    side_phase_deg: float | None = Field(default=None, description="Side phase the check used")


Direction = Literal["increase", "decrease"]


class ValidationError(_Lean):
    """One finding. New fields all have defaults, so old trace lines load."""

    model_config = ConfigDict(extra="forbid")
    LEAN_FIELDS: ClassVar[frozenset[str]] = frozenset({"tier", "param", "direction"})

    code: str
    message: str
    module: str | None = Field(default=None, description="Offending ModuleInstance.id")
    hint: str | None = Field(default=None, description="What the proposer should change")
    severity: str = Field(default="error", description="error | warning")
    stage: str = "designer"
    route: Route | None = Field(default=None, description="None means the default for the code")
    evidence: list[str] = Field(default_factory=list)
    location: Location | None = None
    tier: int | None = Field(default=None, description="Simulator tier that found it")
    param: str | None = Field(default=None, description="The ParamSpec to change")
    direction: Direction | None = Field(default=None, description="Which way to change param")

    @property
    def effective_route(self) -> Route:
        return self.route if self.route is not None else default_route(self.code)

    def __str__(self) -> str:  # LLM-facing one-liner
        where = f" [{self.module}]" if self.module else ""
        hint = f" -> {self.hint}" if self.hint else ""
        return f"{self.severity.upper()} {self.code}{where}: {self.message}{hint}"


Finding = ValidationError

CheckStatus = Literal["ran", "failed", "skipped"]


class SubCheck(BaseModel):
    """One step of a check, such as tier 1's rest step."""

    model_config = ConfigDict(extra="forbid")

    name: str
    status: CheckStatus
    reason: str | None = None


class CheckRun(_Lean):
    model_config = ConfigDict(extra="forbid")
    LEAN_FIELDS: ClassVar[frozenset[str]] = frozenset({"reason", "sub"})

    name: str
    status: CheckStatus
    reason: str | None = Field(default=None, description="Why it was skipped or failed")
    sub: list[SubCheck] = Field(default_factory=list)


def findings_schema_version(findings: list[ValidationError], checks: list[CheckRun]) -> int:
    """1 while no step-2 field is set, so step 1's findings.json keeps its bytes."""
    return 2 if any(x.uses_lean_fields() for x in [*findings, *checks]) else 1
