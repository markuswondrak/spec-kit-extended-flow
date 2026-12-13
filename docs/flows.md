# Flows

Extended Flow is a family of composable flows. Each flow is a self-contained pipeline with its own steps and gates, while issue-to-PR automation and safety boundaries are shared across the family.

Shell steps only interpolate the engine-validated `context.run_id`. User-provided `spec`, `file`, and `issue` text and step stdout are read from the engine-owned run directory (`.specify/workflows/runs/<run_id>/`) instead of being spliced into the command line, so backticks, `$(...)`, and other shell metacharacters in issue bodies can never be executed as shell syntax.

Every flow starts with a `load-models` shell step that resolves model and reasoning-effort overrides from `model.config.json` (see [Reference](reference.md#per-step-models)). For each field, a command step uses its own entry first, then the top-level `default` entry, then its integration's agent default.

The bundle also installs the `analysis-report` preset, which wraps `speckit.analyze` so its report is persisted to `FEATURE_DIR/analysis.md` and the Feature Flow's analysis gate has something to review. See [Reference](reference.md#analysis-report).

The bundle also installs the `sub-agent-delegation` preset, which prepends a mechanism-neutral delegation preamble to the parallelizable core commands. It lets agents run independent work (research unknowns, `[P]` tasks, analyze passes, issue creation) in parallel using whatever delegation capability the active backend exposes, falling back to sequential execution only when no sub-agent primitive exists. See [Reference](reference.md#sub-agent-delegation).

## Router (`spec-kit-extended-flow`)

`workflows/workflow.yml` is the entry router (`requires.speckit_version: ">=1.3.3"`). It validates routing inputs and optional project context via `scripts/validate-route.py`, then either dispatches directly when `flow` is set (`feature`, `bugfix`, or `quick`) or runs a `decision` step (`classify-flow`) when `flow` is empty.

| Step | Type | Description |
|------|------|-------------|
| `resolve-spec` | shell | Resolves `spec`/`file`/`issue` from the run directory |
| `load-models` | shell | Loads per-step model overrides from `model.config.json` |
| `validate-route` | shell | Validates `flow` and `confidence_threshold`; optionally loads `docs/architecture/overview.md` and `AGENTS.md` |
| `classify-flow` | decision | *(auto-route only)* Chooses `feature`, `bugfix`, or `quick` using `spec-kit-decision-step` |
| `route-gate` | gate | *(low or missing confidence only)* Lets the operator pick `[feature, bugfix, quick, abort]` |
| `dispatch-*` | workflow | Dispatches raw inputs to `spec-kit-feature-flow`, `spec-kit-bugfix-flow`, or `spec-kit-quick-flow` |

Auto-routing requires installing the decision step: `specify workflow step add decision --from <release-zip>`. Passing `--input flow=feature|bugfix|quick` skips `classify-flow` with no decision call.

## Feature Flow (`spec-kit-feature-flow`)

The SDD lifecycle for new features. Generates spec, plan, and tasks, runs a consistency analysis reviewed at a human gate, implements the tasks, iterates through Spec-Kit's standard implement/converge loop, reconciles documentation, and ships a PR.

```mermaid
flowchart TD
    A[resolve-spec] --> B{issue?}
    B -->|yes| C[create-branch]
    B -->|no| D[specify]
    C --> D
    D --> E[verify-spec]
    E --> F[🛑 spec-gate]
    F -->|approve| G[plan]
    G --> H[🛑 plan-gate]
    H -->|approve| I[tasks]
    I --> J[analyze]
    J --> J2[🛑 analyze-gate]
    J2 --> K[implement]
    K --> L[converge]
    L --> M{converged?}
    M -->|no: tasks appended| N[implement]
    N --> L
    M -->|yes| O[documentation]
    O --> P[finish]
    P --> Q[✅ done]
```

| Step | Type | Description |
|------|------|-------------|
| `resolve-spec` | shell | Resolves the run's `spec`/`file`/`issue` inputs (issue title, body, and comments) to spec content |
| `load-models` | shell | Loads per-step model overrides from `model.config.json` |
| `create-branch` | shell | *(issue only)* Creates `feature/<issue>-<slug>` branch |
| `specify` | command | Generates the specification from your input |
| `verify-spec` | shell | Confirms the specification was actually written |
| `spec-gate` | gate | 🛑 Human approval before planning |
| `plan` | command | Creates implementation plan (infers from project) |
| `plan-gate` | gate | 🛑 Human approval before task generation |
| `tasks` | command | Generates actionable task breakdown |
| `analyze` | command | Cross-artifact consistency & coverage analysis (standard) |
| `analyze-gate` | gate | 🛑 Human approval after the consistency analysis, before implementation |
| `implement` | command | Implements the tasks |
| `converge` | command | Assesses code against spec/plan/tasks; appends remaining work (standard) |
| `documentation` | command | Updates all documentation layers |
| `finish` | command | Cleans up, commits, opens PR when issue provided |

**Safety caps:** The implement/converge loop maxes out at 5 iterations — if converge still appends tasks after the cap, the workflow fails with a clear error. Human gates let you inspect and approve each phase: the specification, the plan, and the consistency analysis before implementation. Workflow state is persisted — resume from any interruption with `specify workflow resume <run_id>`.

## Bugfix Flow

A standard Spec-Kit bug lifecycle for surgical bugfixes. It skips spec/plan/tasks generation and uses the upstream `bug` extension's assessment, fix, and verification commands.

```mermaid
flowchart TD
    A[resolve-spec] --> B{issue?}
    B -->|yes| C[create-branch fix/]
    B -->|no| D[bug-assess]
    C --> D
    D --> E[resolve-bug-context]
    E --> F[assessment-gate]
    F -->|approve| G[bug-fix]
    G --> H[bug-test]
    H --> I{verified?}
    I -->|yes| J[finish]
    I -->|no| K[stop]
    J --> L[✅ done]
```

1. **Assess** — Standard bug assessment writes `.specify/bugs/<slug>/assessment.md`
2. **Approve** — Human gate reviews the assessment before source changes
3. **Fix** — Standard bug fix applies remediation and records `fix.md`
4. **Test** — Standard bug test verifies the fix and records `test.md`
5. **Finish** — Extended Flow cleans up, commits, and opens a PR when an issue was provided

When started from a GitHub issue, the Bugfix Flow creates a `fix/<issue>-<slug>` branch and opens a PR with a `fix:` conventional commit prefix.

**Safety:** The upstream bug commands refuse ambiguous or invalid bug reports and do not overwrite existing reports automatically. Extended Flow adds a human assessment gate and fails unless verification is `verified`.

## Quick Flow

A lightweight pipeline for trivial, well-defined changes. It skips spec and task-list generation; instead it produces a **minimal plan** that a human approves at a gate before implementation. That approved plan is also the review baseline. It uses a **self-fixing review** in a single pass — the reviewer finds issues and fixes them in one step.

```mermaid
flowchart TD
    A[resolve-spec] --> B{issue?}
    B -->|yes| C[create-branch]
    B -->|no| D[init-quick]
    C --> D
    D --> E[quick-plan]
    E --> F{plan gate}
    F -->|approve| G[quick-implement]
    F -->|reject| H[❌ abort]
    G --> I[quick-review]
    I --> J{PASS?}
    J -->|yes| K[doc-check]
    J -->|no| N[preserve WIP commit]
    N --> O{review resolution}
    O -->|ship-partial| K
    O -->|escalate| P[Feature Flow handoff]
    O -->|abort| H
    K --> L[finish]
    L --> M[✅ done]
```

1. **Init** — Create or reuse the feature directory and `feature.json` pointer
2. **Plan** — Produce a minimal plan from the instruction (no tasks.md)
3. **Plan Gate** — Human reviews `plan.md`; approve to implement, reject to stop
4. **Implement** — Direct implementation from the instruction and approved plan
5. **Review + Fix** — Self-fixing review against the approved plan in a single pass
6. **Review Resolution** — A FAIL first preserves a WIP commit, then offers partial ship, Feature Flow escalation, or abort
7. **Doc Check** — Lightweight documentation impact check
8. **Finish** — Cleanup, commit, PR

| Step | Type | Description |
|------|------|-------------|
| `resolve-spec` | shell | Resolves the run's `spec`/`file`/`issue` inputs (issue title, body, and comments) to instruction content |
| `load-models` | shell | Loads per-step model overrides from `model.config.json` |
| `create-branch` | shell | *(issue only)* Creates `feature/<issue>-<slug>` branch |
| `init-quick` | shell | Creates or reuses the feature directory and writes `feature.json` with `type: "quick"` |
| `quick-plan` | command | Produces a minimal `plan.md` from the instruction |
| `quick-plan-gate` | gate | Human approves or rejects the plan |
| `quick-implement` | command | Implements the change from the instruction and approved plan |
| `quick-review` | command | Self-fixing review against the approved plan: reviews and corrects in one pass → PASS or FAIL |
| `preserve-quick-review` | shell | On FAIL, commits the current work before a human decision |
| `quick-review-resolution` | gate | On FAIL, choose partial ship, Feature Flow handoff, or abort |
| `doc-check` | command | Lightweight documentation impact check, flags conflicts |
| `finish` | command | Cleans up, commits (`chore:` prefix), opens PR when issue provided |

**When to use Quick Flow:** Label renames, message additions, small tweaks — changes that are unambiguous, localized, and need no design decisions. Explicitly deferred or out-of-scope plan items do not fail review. If an in-scope issue remains after the self-fixing review, Quick Flow preserves the work and lets the operator ship the reviewed partial change, escalate the branch to Feature Flow, or abort.
