# EGM review, Stage 9: Implementation Readiness Test

Target: [design_draft.md](design_draft.md), DetailedRange 690..end (FeatureRange read for reference), at commit 85844b5. Standard: implementation-readiness-standard. Route: cloud session, fresh general-purpose subagents given their EGM persona files, read-only by prompt. Reports lightly condensed by the Elephant.

---

## Implementation Readiness, Stage 9 (lines 690–1054)

**Verdict: not ready.** Stage 1 could start tomorrow; stages 3–5 leave file formats, type ownership and stage boundaries to the engineer.

#### 🔴 Blockers
1. **Stage 4 has no defined part list (702–703, 889–892, files 19, 21).** `extract` covers "every part used by a placed module", but nothing is placed until stage 5; a part needed later forces another owner run; real gears (`32270`, `32498`) are in no placed module, so G4's gear case and the broken-copy `ldraw_library` check (562) lack real data. **Fix:** explicit input list (`parts` in `lock.json` or `--parts`): drive base, IR module, candidate beams for each axle track, gear test model; state the gear rejection runs on the synthetic table only.
2. **`model.mpd` format undefined and lossy on read-back (523–534, files 18, 40).** No grammar for `!BOTSPAWN JOINT`, `!BOTSPAWN GEAR`, header; nowhere for `allowed_contacts`, root instance, brick, sockets, mounts. `botspawn check` on the unmodified reference would report collisions `validate` allowed; `GEOM_UNCONNECTED` cannot find the brick; test 40 "reads it back identical" cannot pass. **Fix:** exact token order for each line; `!BOTSPAWN CONTACT`, `!BOTSPAWN ROOT` or equivalent; define identical as field-by-field `Assembly` equality.

#### 🟡 Major
3. **Files not assigned to stages (692–706 vs 708–1035).** File 3 needs `geometry/types.py` (stage 3) for stage 1 work; file 44 mixes stage 1 and stage 5 tests; file 8 records `geometry_fingerprint` before `table.py` exists. **Fix:** tag each entry or change with its stage.
4. **Import cycles (files 3, 4, 13, 16, 17).** validators↔geometry.checks; modules/base↔geometry types; `assemble(rs)` takes `ResolvedSpec`; `Location` placed in `geometry/types.py` (line 200) and `validators/base.py` (737). **Fix:** state type ownership and import direction; checks take an `Assembly` and return plain data.
5. **Integer poses vs half-LDU connectors (231–234, 252, 529).** `seat()` will produce half-LDU origins. **Fix:** half-LDU integers, `Fraction`, or connectors on whole LDU with extract refusing others.
6. **Placement contract ambiguous (files 4, 5, 13; 302–313).** "`Module.resolve` is a wrapper" vs `resolve` as a dataclass field; sockets and devices twice; `SubModel.mount` is a `Pose` but `assemble` needs the mount's holes; turns field in no type; `seat()` gets only an axis, so rotation about it is free. **Fix:** field-by-field `SubModel`→`ResolvedModule` mapping; define `Mount` and `PosedSocket` with holes; define each connector's full frame and how `seat` uses it.
7. **Data schemas unspecified (files 21, 22, 25, 26; 247–263, 279).** `parts.json` top level and `schema_version`, connector field names, hole numbering 0 or 1 (253 vs "hole 1" at 325), `lock.json` keys, `boxes.json` split-plane format, override record; LDraw release and shadow commit not chosen. **Fix:** pydantic models as schema plus one example record per file.
8. **Extraction contradicts the spike (265; file 19).** Shadow data alone gives beam `32524` one hole; the rest come from primitives. `source` has only `shadow`, `override`. **Fix:** merge order shadow → primitives → override; `primitive` source; behaviour on disagreement.
9. **Owner-blocking steps not listed (110–126, 699, 702–706).** Rebrickable terms (legal call), Q2 part substitution (design change), stage 4 hand-off (what to run, commit, what if the 0.5 LDU check refuses). **Fix:** "Blocks on owner" list with inputs and outputs.
10. **Test plan gaps (files 36–44).** No tests for `seat`, `assemble`, `table.py`/fingerprint/hook, `extract` box splitting and `setup` SHA (local fake archive), `GEOM_UNCONNECTED` + suppression, `GEOM_NOT_PLACED`, `GEOM_NO_GEOMETRY_DATA`, `BAD_PARAMS` naming the replacement, unique `run_id`, removed prompt gear line, tolerant `load_inventory`, `botspawn validate --out` three files, `botspawn geometry` without the extra, `INVENTORY_SHORT` with `location.parts`; file 42 omits the 90% box-coverage test (277) and the pyldraw3 empty-holes test (562).
11. **No mechanism for the replacement-parameter hint (343–345, 650–654; file 4).** `resolve_with_defaults` raises a generic unknown-params error. **Fix:** `renamed: dict[str, str]` on `ModuleInfo` and a hint template.

#### 🟢 Nits
- `GEOM_UNCONNECTED` (one part) has "same rule" for pairs; `via` part exempt against both holes for collisions.
- `CheckRun.status` lacks `skipped`; say where `CheckRun` lives.
- Skip list: line 744 has `DUPLICATE_INSTANCE_ID`, 397 does not.
- `GEAR_MESH_DISTANCE` hint still says "Set gear_center_distance_studs"; give the new text.
- `botspawn geometry accept` runs pytest (dev-only); say how and where the test count comes from.
- No default chosen for `axle_track_studs`, yet `examples/reference.json` uses defaults.
- `loop.py` docstring "12:20 gears need 1.0 studs" wrong under the new rule.
- `conftest.py` should also skip `ldraw_library` tests when pyldraw3 is missing.
- `ruff check` conditional; require or drop.

---

## Codebase Details Goldfish, Stage 9 (lines 690–1054)

Checked every plan entry against `src/botspawn`, `tests`, `data`, `pyproject.toml`, `README.md`, `docs/`.

1. 🔴 **Blocker: planned imports form cycles (entries 3, 4, 13, 16, 17).** `modules/base.py` imports `Pose`/`SubModel` while `PosedSocket`/`PosedDevice` wrap `Socket`/`Device` from `modules/base.py`; `validators/base.py` imports `geometry.assemble`/`checks` while `checks.py` builds `ValidationError` and `assemble(rs)` takes `ResolvedSpec`. Today the graph is acyclic (`validators/base.py:15-19`, `codegen/pybricks.py:9-10`). **Fix:** one home for shared types that imports nothing from the other side (`geometry/types.py` with `Socket`, `Device`, `Location`, or `findings.py` per `architecture.md:636`), or mandated lazy imports with `model_rebuild()`.
2. 🔴 **Blocker: `assemble` runs inside `resolve_spec`, before attachment checks (entry 3).** `resolve_spec` knows only `DUPLICATE_INSTANCE_ID`, `UNKNOWN_MODULE`, `BAD_PARAMS` (`validators/base.py:56-85`); `ATTACH_*`, `ROOT_*` come later (`:159-247`). `assemble` would run on a missing socket, kind mismatch, zero or two roots, outside the try/except. Would crash `test_attach_errors` (`tests/test_validators.py:61-68`) and `test_inventory_short_when_two_drive_bases` (`:77-88`). `ROOT_COUNT`, `ROOT_ATTACHED` missing from the skip list. **Fix:** move `assemble` into `validate()` after `check_attachments`, wrapped like a check; add `ROOT_*` to the skip list.
3. 🔴 **Blocker: test breakage understated (entries 43, 44).** `test_loop.py`: no 1.5 values "remain"; `bad_then_good` (`:17`, `:24`) uses removed drive-base gear params → `BAD_PARAMS`; `GEAR_MESH_DISTANCE` becomes `module_author`, so the loop stops at attempt 1, breaking `:36`, `:41`, `:67`, `:73`; `:82` asserts `DRIVE_DRIVE_GEAR_RATIO = 3.0`. **Fix:** name a `designer`-route mistake for convergence and lessons tests (e.g. `PORT_CONFLICT` + `ATTACH_MISSING`); state the new codegen assertion. `test_validators.py`: gear tests "moved to the gripper" cannot fire through `validate()` once `resolve` computes the distance (name a fake module or monkeypatched `LIBRARY`); `test_lift_torque_check` (`:103-104`) passes `gear_center_distance_studs` → `BAD_PARAMS`; not listed.
4. 🟡 **Major: how `Module.resolve` wraps `place` is undefined (entry 4).** `resolve` is a dataclass field (`modules/base.py:98-102`) called by `resolve_with_defaults` (`:122`), which the plan says is unchanged. Source of `sockets`, `devices`, `mounts_on`, `load` for placed modules unstated. `BAD_PARAMS` "naming the replacement" has no mechanism (generic "unknown params" `:119-121`, hint "Fix the parameter." `validators/base.py:83`).
5. 🟡 **Major: new `Device` fields have no defaults (entry 4).** `part: str | None`, `pose: Pose | None` are required in pydantic v2; breaks `Device(role=, kind=)` at `library.py:98-99, 164, 199, 238, 276, 352, 414`. **Fix:** `= None`, or drop them (`PosedDevice` has both).
6. 🟡 **Major: `CheckRun` and `Location` have no settled home;** `CheckRun.status` lacks a not-run value.
7. 🟡 **Major: the table cannot run the G4 gear case (entries 21, 40).** The two-gear model needs `32270`, `32498`, `32524` and axles, not in the placed modules → `GEOM_NO_GEOMETRY_DATA`. **Fix:** add them to the extract list, or state the gear case uses the synthetic fixture.
8. 🟡 **Major: the table test hook is unspecified (entry 14).** Checks take `(rs)` with no table; say env var, setter + `cache_clear`, or monkeypatch. Default path is cwd-relative; reuse `DATA_DIR` (`inventory/catalog.py:87`).
9. 🟡 **Major: `validate()` cannot tell which checks are geometry checks** (`DEFAULT_VALIDATORS` is flat, `validators/base.py:406-413`). Name a `GEOMETRY_VALIDATORS` list or a marker.
10. 🟡 **Major: no file-to-stage mapping.** `Attempt.geometry_fingerprint` (stage 1) needs `parts.json` (stage 4); which `library.py` edits land in stage 1 vs 5.
11. 🟢 Nit: hints breaking the fixed-template rule: `GEAR_MESH_DISTANCE` "Set gear_center_distance_studs=…" (`validators/base.py:303`), `SOCKET_CROWDED` "A front mount fits one module" (`:244`).
12. 🟢 Nit: `INVENTORY_SHORT` instance ids into `location.parts` (part ids).
13. 🟢 Nit: `_place_ir_front()` takes no `params`; contract is `place(params)`.
14. 🟢 Nit: stale docs not listed: `README.md:99` (/32), `architecture.md:739-742` (hint example), `architecture.md:224` (`checks_run` row), `designer.md:147` (`build(params) -> LDrawSubmodel`), `designer.md:313` (`GEOM_SOCKET_OFF_GRID`), `designer.md:98-108` (`bbox_ldu` in `data/parts.json`), `modules/base.py:89` (field description names `axle_track_mm`, `gear_ratio`).
15. 🟢 Nit: `botspawn check` exit codes for warnings-only and no-`!BOTSPAWN` files undefined.
16. 🟢 Nit: grid validation on sockets and mounts (body) vs `PosedSocket` only (entry 13); `mount: Pose` vs `Mount` model.

**Checked and consistent:** `pyldraw3==1.7.0` matches the spike; `.botspawn/` in `.gitignore`; `LoopResult` is a dataclass so a default `stopped_reason` is safe; `run_id` is `run-{int(time.time())}` (`loop.py:166`); catalog has `32270`, `32498`, `32524`, `4519`, `32073`; codegen reads `drive_gear_ratio`, `axle_track_mm` from `geometry`.

---

## Style Goldfish (DetailedRange findings)

See [critic_report.md](critic_report.md), style section: findings 9, 10, 11 and 20 to 24 are in the DetailedRange.
