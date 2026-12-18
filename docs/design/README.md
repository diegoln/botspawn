# Step design docs

Each step of the build order in [architecture.md](../architecture.md#how-the-step-design-docs-hang-off-this-one)
gets one design doc here, written and reviewed with Google's
[Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model)
(EGM, Apache-2.0, v0.2.0). A step doc refers to architecture.md for the shared
contracts and only specifies what its step adds.

| Step | Folder | EGM phase | Approved doc |
|---|---|---|---|
| 1. Geometry | [01-geometry/](01-geometry/) | Approved 2026-12-03 after review ([consolidated review](01-geometry/consolidated_review_report.md), [resolution](01-geometry/goldfish_review_report.md)) | [01-geometry.md](01-geometry.md) |
| 2. Legs and kinematic simulation | [02-legs/](02-legs/) | Draft 3 after two reviews, waiting for the owner's approval ([intake](02-legs/brainstorm_intake.md), [concepts brief](02-legs/concepts_brief.md), [draft 3](02-legs/design_draft.md), [draft 1 review](02-legs/draft_review_report.md), [draft 2 review](02-legs/draft2_review_report.md)) |

## How EGM runs in this repo

EGM has two roles. The **Elephant** is the long-context agent that knows the
project, holds the architecture and writes the design; it writes no code
during design. The **Goldfish** are reviewers started fresh for each review,
with no conversation history, that read only the files they are given and
report findings. A review run in the same context as the author is not a
Goldfish review.

EGM's three phases, as its skills define them, and what each leaves in the
step folder:

| Phase | What happens | Human gate | Files |
|---|---|---|---|
| Brainstorm | 1. The Elephant asks open questions until the problem is clear and states an anchored working hypothesis. 2. Seven Goldfish lenses review the hypothesis in parallel; a synthesizer merges them. 3. The owner and the Elephant iterate. | Before step 2 ("Review with Goldfishes"), and at the hand-off to drafting | `brainstorm_intake.md` (our addition, see below), `concepts_brief.md` |
| Draft | The Elephant writes the design doc from EGM's template: overview, problem, goals, non-goals, open questions, user journeys (Given/When/Then), technical plan, alternatives, non-functional requirements, detailed implementation plan with target files and a verification plan. On a decision with real alternatives it offers up to three options, unranked, and the owner picks. | Each section, unless the owner asks for the whole draft at once | `design_draft.md` |
| Review | Five sequential Goldfish stages: 5 zoom-out, 6 comprehension, 7 critic (design, structural, style), 8 intermediate zoom-out, 9 implementation readiness (readiness, codebase details, style). Findings are resolved before the next stage. | After each stage, unless the owner picks the uninterrupted flow | `zoom_out_report.md`, `comprehension_report.md`, `critic_report.md`, `intermediate_zoom_out_report.md`, `implementation_readiness_report.md` (or one `consolidated_review_report.md`), `goldfish_review_report.md` |
| Approve | The owner approves the reviewed draft; only then does implementation start. | Yes | `docs/design/<NN>-<name>.md` |

### Where we adapt EGM, and why

1. **Folder names.** EGM's default is `docs/designs/<feature>.md` with a
   `SITEMAP.md`. This repo already names `docs/design/` in architecture.md, so
   approved docs go to `docs/design/<NN>-<name>.md`, working artifacts to
   `docs/design/<NN>-<name>/`, and this README is the design index (EGM accepts
   a `README.md` index when there is no `SITEMAP.md`). The `EGM artifact
   directory:` line in the root `CLAUDE.md` points EGM at the current step's
   folder; change it when the next step starts.
2. **Working files are committed.** EGM writes its brief, draft and reports to
   the working directory. Here they are committed to the step folder, so the
   owner can read them on GitHub and any later session can pick them up.
3. **A written intake for brainstorm step 1.** EGM asks its clarifying
   questions in chat, over several turns. The owner often answers by voice,
   relayed through another session, so the questions, the context behind them
   and the working hypothesis are also written to `brainstorm_intake.md`.
   The questions stay open-ended, as EGM requires; answers go back into that
   file before the readiness gate.
4. **Two ways to run Goldfish.**
   - *Locally, with the official plugin* (preferred when the owner runs a
     phase on a laptop): `claude plugin marketplace add google/elephant-goldfish-model`,
     `claude plugin install egm@egm`, then `/egm:egm-brainstorm`,
     `/egm:egm-draft docs/design/01-geometry/concepts_brief.md`,
     `/egm:egm-review docs/design/01-geometry/design_draft.md`. The plugin's
     reviewer agents have only Read, Grep and Glob and skip `CLAUDE.md`
     (`omitClaudeMd: true`), which is EGM's isolation guarantee. It needs
     Claude Code 2.1.271 or later.
   - *In a cloud Claude Code session without the plugin*: the Elephant clones
     the EGM repo at a pinned commit and starts each Goldfish as a new
     subagent with no conversation history. The prompt tells it to read its
     persona file (`agents/<lens>.md`) and the standard EGM names for that
     stage, then the target files, by absolute path, and to use read-only
     tools only. EGM allows this route ("spawn a general-purpose subagent and
     tell it to read that persona file first"). The difference from the
     plugin: the subagent's tool list is enforced by its prompt, not by
     configuration, and it may load `CLAUDE.md`. That is why `CLAUDE.md` holds
     only the artifact-directory line. Each report records which route ran.
5. **What the Goldfish read.** The step folder, the files the hypothesis or
   draft names (architecture.md, the component specs, prior-art.md, the code
   under `src/`), and the spike under `spikes/`. Never this chat or the
   owner's messages: what the owner decided is written into the step files
   first, so a Goldfish sees it as part of the document.
6. **Step 1 ran the draft and the review without stopping in between.** The
   owner approved the four concepts-brief decisions and asked for the whole
   draft at once and then the Goldfish review. The five review stages ran in
   EGM's consolidated (uninterrupted) flow: each stage's reviewers read the
   same draft, and findings are resolved together with the owner after
   `consolidated_review_report.md`, not between stages.

### What each Goldfish checks

| Lens (persona file) | Checks | Brainstorm | Review stage |
|---|---|---|---|
| Zoom-out (`zoom_out.md`) | Are we building something we do not need yet; could an existing library or module do it; dead ends | yes | 5, 8 |
| Comprehension (`comprehension.md`) | Can a newcomer state the goal, the plan and the open risks from the document alone | yes | 6 |
| Design critic (`design_critic.md`) | Correctness of the design, failure modes, missing cases, unjustified decisions | yes | 7 |
| Structural (`structural.md`) | Module boundaries, dependencies, contracts, coupling | yes | 7 |
| Style (`style.md`) | Plain English, banned adjectives, document structure | no | 7, 9 |
| Implementation readiness (`implementation_readiness.md`) | Could an engineer start tomorrow: target files, interfaces, test plan, order | yes | 9 |
| Codebase details (`codebase_details.md`) | Does the plan match the code that exists (names, signatures, data files) | yes | 9 |
| Inventive catalyst (`inventive_catalyst.md`) | Which trade-off the design accepts as unavoidable, and whether a known transform removes it | yes | no |

### How each EGM principle is kept

- **Elephant holds the architecture and writes no code during design.** The
  only code written before approval is the spike in `spikes/`, which is
  throwaway, imports nothing from `src/` and is imported by nothing. It ran
  before the hypothesis so that the design rests on behaviour we observed.
- **Goldfish are stateless.** Every reviewer starts fresh, sees files only,
  and gets the same prompt shape. No reviewer is reused across stages.
- **Artifact first.** Briefs, drafts and reports are files in the step
  folder; the chat carries only short status and links.
- **Humans decide at the gates.** The Elephant stops at each gate listed
  above and asks the owner. Architecture choices with real alternatives are
  offered as up to three unranked options.
- **Critique first, no flattery, plain English.** Reports lead with what is
  wrong or risky; EGM's banned adjectives are not used in any step file.
- **Reviews are sequential by stage, parallel within a stage.** Stage 6
  starts only after stage 5's findings are resolved, and so on.
- **Approval before implementation.** No `src/` change for a step lands
  before its approved doc does.
