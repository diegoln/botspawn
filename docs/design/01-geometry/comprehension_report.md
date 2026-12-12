# EGM review, Stage 6: Comprehension Test

Target: [design_draft.md](design_draft.md) alone, no context files, no document standard. FeatureRange 1..689, DetailedRange 690..end, at commit 85844b5. Route: cloud session, fresh general-purpose subagent given agents/comprehension.md, run directly (no synthesizer).

## Paraphrase: what the document proposes

Step 1 gives two modules, `drivebase.2wd` and `sensor.ir_front`, real LEGO part positions. A new `place(params)` function on each module returns a `SubModel`: placed parts with integer poses, the joints it intends (which pin or axle joins which hole to which hole), sockets and a mount. Per-part geometry (connectors and collision boxes) is extracted once on the owner's machine from the LDraw library, the LDCad shadow library and hand-written overrides, using pyldraw3. The result is committed as `data/geometry/parts.json`, so checks and tests run anywhere without pyldraw3. `assemble` places attached modules with the formula `P_A ∘ S ∘ Rx(180°) ∘ inverse(M)`. New `GEOM_*` checks then test held joints, connectivity, box collisions and gear spacing. Every finding gets a `route`. Findings inside one module go to `module_author`, are hidden from the LLM and from `Lessons`, and stop the loop. Findings between modules go to `designer`. The doc also fixes the gear divisor (/32 to /16) everywhere, uses `rules_version` so `Lessons` ignores old lessons, imports the real 31313 inventory, and writes and reads `model.mpd` with `!BOTSPAWN` meta lines.

## Paraphrase: how the existing system works

Library modules declare part counts and parameters by hand. `resolve()` turns parameters into a `ResolvedModule`, and `validate()` runs `DEFAULT_VALIDATORS`. Those validators cover inventory against a 31313 kit list written from memory, attachments to sockets (`SOCKET_CROWDED`, `ATTACH_*`) and gear distance using `(t1+t2)/32`. In the design loop, an LLM proposer writes a spec and the validator checks it. The loop retries on any error, up to six attempts, and logs each attempt to `.botspawn/trace.jsonl`. `Lessons` counts errors that carry hints and feeds them back into the prompt as rules. `render_prompt` includes a gear-distance rule. Codegen reads geometry keys such as `wheel_diameter_mm` and `axle_track_mm` from the resolved module.

## Findings

1. 🟡 **Major — lines 28-29 vs 408, 474 (Overview; Checks; The loop). A designer-routed warning the LLM cannot act on.** The Overview says "only the findings the LLM can act on ever reach it". But `GEOM_NOT_PLACED` (a module has no `place()`) is routed `designer`, and `previous_errors` holds every route-`designer` finding. The doc never says whether warnings reach the proposer. **Fix:** state whether warnings go into `previous_errors`. Route `GEOM_NOT_PLACED` so the LLM does not see it, or explain what the LLM is expected to do about it.
2. 🟡 **Major — lines 400-405, 870-871 (Checks table). "Same rule" does not fit single-part findings.** `GEOM_UNCONNECTED` concerns one part, so "both parts" has no meaning there. **Fix:** give its route rule explicitly (break at a mount joint: `designer`; otherwise `module_author`).
3. 🟡 **Major — lines 404, 532-534. "Joined" is undefined for the `via` part, and plain LDraw files will fail the collision check.** A pin overlaps both parts it joins; with no joints in a plain file every pin-in-hole pair would be a collision. **Fix:** a `via` part counts as joined to both parts; say what the collision check does with no joints (skip pairs whose connectors coincide, or document the noise).
4. 🟡 **Major — lines 443-444, 716, 737. `stage`, `route` and the "prefix default" are unexplained.** `designer` is a stage, a route and the LLM role; no prefix-to-route table includes `GEOM_`. **Fix:** define `stage` vs `route`; add the table; one name for the LLM role.
5. 🟡 **Major — lines 465 vs 744-746. Skip list and `checks_run` statuses disagree.** Status is `ran`/`failed` but skipped checks are "recorded as not run"; line 397 omits `DUPLICATE_INSTANCE_ID`, line 745 includes it. **Fix:** add `skipped`; one code list.
6. 🟡 **Major — lines 367-370. Socket origin defined circularly** (socket origin from the mount's hole, mount origin from the socket). **Fix:** define the socket origin from A's own parts, then the mount relative to it.
7. 🟡 **Major — lines 692-706 vs 708-1035. The 47 files are not mapped to the six stages.** **Fix:** tag each file entry with its stage.
8. 🟡 **Major — lines 23, 64. "31313" is never identified** as the LEGO MINDSTORMS EV3 set. **Fix:** define on first use.
9. 🟢 Nit — line 350. Socket kinds `beam_face`, `front_mount`, "slot" and `ATTACH_*` undefined. **Fix:** one line per kind.
10. 🟢 Nit — lines 308, 844. `allowed_contacts` has no reason field; `SubModel.mount` is a `Pose` but a `Mount` model is listed; the grid validator is on `Socket`/`Mount` in one place and `PosedSocket` in another. **Fix:** make types match text.
11. 🟢 Nit — lines 323 vs 856. Two signatures for `seat` (`connector` vs `connector_index`).
12. 🟢 Nit — lines 349, 762, 311. Codegen, `GearPair` vs `GearMesh`, `Device` and ports, id notation (`drive.top` vs `drive/beam_left`) undefined.
13. 🟢 Nit — lines 95, 266, 89. "Owner's decision 1–4", "answer 3", "spike finding" referenced by number only. **Fix:** one-clause summary at first use.
14. 🟢 Nit — line 464. No bump policy for `RULES_VERSION`.
