# Spec-Kit Extended Flow

[![GitHub Release](https://img.shields.io/github/v/release/markuswondrak/spec-kit-extended-flow)](https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest)
[![GitHub Actions Workflow Status](https://img.shields.io/github/actions/workflow/status/markuswondrak/spec-kit-extended-flow/release-preset.yml)](https://github.com/markuswondrak/spec-kit-extended-flow/actions/workflows/release-preset.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

<img width="1672" height="941" alt="extended-flow" src="https://github.com/user-attachments/assets/23828cb1-e05d-4227-a812-3f6254e4be5e" />

**A complete agentic engineering pipeline that turns intent into working, reviewed, documented software.** Built on [Spec-Kit](https://github.com/github/spec-kit), it extends the standard SDD workflow with deterministic quality gates and living documentation — so every feature that ships is reviewed for correctness *and* documented in sync with the code.

---

- [The Vision](#the-vision)
- [Quickstart](#quickstart)
- [Flows](#flows)
- [Reference](#reference)
- [Operations](#operations)
- [License](#license)

---

## The Vision

The standard Spec-Kit workflow is `specify → plan → tasks → implement`. That's a great start — but it treats implementation as the finish line. For a codebase that grows over time, that's a trap: every cycle adds code without systematic review, documentation drifts silently, and the project gets harder to reason about.

Extended Flow closes the loop. **Intent in, working software out — reviewed against the spec, documented in sync with the code, and shipped as a pull request.** Three principles drive the design:

- **Sustainable.** Every cycle leaves the project healthier. Specs are reviewed against implementation, documentation is reconciled with code, and conflicts are flagged for human resolution — never silently ignored.
- **Agentic.** The pipeline runs end-to-end with AI agents, but with deterministic guard rails and human gates at the right moments. When autonomy conflicts with safety, safety wins.
- **Pipeline.** Each stage feeds cleanly into the next. The output of `resolve-spec` becomes the input of `specify`. The output of `review` drives `fix`. The output of `documentation` feeds into `finish`. No guessing, no regex-based format detection, no silent failures.

| | Standard SDD | Extended Flow |
|---|---|---|
| After implementation | ✅ Done | 🔄 Convergence Loop |
| Documentation | Manual, drifts | Auto-reconciled per layer |
| Code-vs-docs conflicts | Silent | Flagged for human resolution |
| Issue → PR | Manual | Automated branch, commit, PR |

### How the principles become concrete

- **Convergence Loop.** After implementation, Spec-Kit's standard `speckit.converge` command assesses the codebase against the spec, plan, and tasks. If it finds remaining work, it appends new tasks and `speckit.implement` runs again. This loops until converge reports no remaining tasks — up to 5 iterations max. Built entirely on standard Spec-Kit commands.
- **Documentation Reconciliation.** After a passing review, a Documentation agent scans all implementation diffs and updates every documentation layer (global constraints, architecture decisions, interface contracts, AI debt register). **Code-vs-docs conflicts are flagged for human resolution — never auto-resolved.** This is a core invariant.
- **Issue → PR automation.** When started from a GitHub issue, the workflow automatically creates a feature branch, cleans up temporary files, commits all changes, and opens a pull request that closes the issue.
- **Analysis Gate.** Spec-Kit's `speckit.analyze` is strictly read-only, so its cross-artifact consistency findings used to evaporate. The `analysis-report` preset wraps that command so the report is written to `FEATURE_DIR/analysis.md`, and the Feature Flow pauses at an analysis gate after it — the last safety net before code is written is now readable and can stop the run. See [Reference](docs/reference.md#analysis-report).
- **Sub-agent delegation.** The bundle also installs `sub-agent-delegation`, a capability-first preset that lets agents run independent work in parallel using whatever delegation capability the active backend actually exposes. It reads the active integration from `.specify/integration.json` only to look up a hint row (Claude `Task`, Copilot `runSubagent`, opencode `task`, pi `subagent`) and to report which integration ran — the key never decides whether to delegate. Backends with no sub-agent primitive run the same items sequentially. See [Reference](docs/reference.md#sub-agent-delegation).

### A family of flows

Extended Flow ships a **family of composable flows** behind a single **entry router** (`spec-kit-extended-flow`). All child flows share issue-to-PR automation and clear safety boundaries. The family has four workflows:

- **Router** (`spec-kit-extended-flow`) — validates optional routing overrides, classifies the request when `flow` is omitted using the `decision` step, pauses at a confidence gate if needed, and dispatches to a child flow.
- **Feature Flow** (`spec-kit-feature-flow`) — the SDD lifecycle for new features (`specify → plan → tasks → analyze → implement → converge → documentation → finish`).
- **Bugfix Flow** (`spec-kit-bugfix-flow`) — the standard Spec-Kit bug lifecycle (`assess → fix → test → finish`), skipping spec/plan/tasks generation.
- **Quick Flow** (`spec-kit-quick-flow`) — a lightweight pipeline for trivial, well-defined changes (`plan → plan-gate → implement → review-fix → resolution → doc-check → finish`). A minimal plan is approved at a human gate and becomes the review baseline; no spec or task-list, and the self-fixing review runs in a single pass.

See [Flows](docs/flows.md) for the full diagrams and step-by-step breakdown. The family is designed to grow — future flows slot in as peers.

---

## Quickstart

```bash
# 1. Install the complete bundle (3 presets + extension + 4 workflows)
#
# Option A — For users (remote, from this repo's HTTPS catalog)
#   Register the project-owned catalog once, then install the bundle in one step.
CATALOG=https://raw.githubusercontent.com/markuswondrak/spec-kit-extended-flow/main/catalog
specify extension catalog add "$CATALOG/extension-catalog.json" --name spec-kit-extended-flow --install-allowed --priority 1
specify preset catalog add "$CATALOG/preset-catalog.json" --name spec-kit-extended-flow --install-allowed --priority 1
specify workflow catalog add "$CATALOG/workflow-catalog.json" --name spec-kit-extended-flow
specify bundle catalog add "$CATALOG/bundle-catalog.json" --id spec-kit-extended-flow --priority 1
specify bundle install spec-kit-extended-flow
#   Workflow functions resolve per-step models; bundles cannot ship them yet
#   (github/spec-kit#5831), so install them separately:
specify workflow function add extendedflow --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/extendedflow-functions.zip

# Option B — For developers of this flow (local checkout)
#   Spec-Kit's bundle installer resolves extensions through the extension
#   catalog only, so both extensions must be installed separately first:
specify extension add bug
specify extension add --dev .
specify preset add --dev .
# `--from` expects a ZIP package URL; do not pass a bare repository URL.
specify bundle install .
specify workflow function add extendedflow --dev functions/extendedflow

# 2. Run the Router (requires decision step for auto-routing; see Prerequisites)
specify workflow run spec-kit-extended-flow \
  --input spec="Build a REST API for managing todos with CRUD operations"

# Or force a specific child workflow directly (skips the decision step)
specify workflow run spec-kit-extended-flow \
  --input flow=feature \
  --input spec="Build a REST API for managing todos with CRUD operations"
```

**What happens:** When `flow` is omitted, the router classifies the request using Spec-Kit's `decision` step (with optional `docs/architecture/overview.md` and `AGENTS.md` context), pauses at `route-gate` when confidence is missing or `<= confidence_threshold` (default `0.8`), and dispatches to `spec-kit-feature-flow`, `spec-kit-bugfix-flow`, or `spec-kit-quick-flow`. Passing `flow=feature|bugfix|quick` skips classification completely.

### Bugfix Quickstart

The bundle installs all four workflows (router + three child flows). Run the Bugfix Flow directly:

```bash
specify workflow run spec-kit-bugfix-flow \
  --input issue="42"
```

**What happens:** The workflow uses Spec-Kit's standard bug assessment, fix, and verification commands, pauses for assessment approval, then commits and opens a PR.

### Quick Flow Quickstart

The bundle installs all four workflows (router + three child flows). Run the Quick Flow directly:

```bash
# Run with a plain-text instruction
specify workflow run spec-kit-quick-flow \
  --input spec="Rename the login button label to Sign In"

# Or from a GitHub issue
specify workflow run spec-kit-quick-flow \
  --input issue="42"
```

**What happens:** The workflow writes a minimal plan from your instruction and pauses at a plan gate for your approval. The approved scope guides implementation and review, then the flow checks documentation impact and commits and opens a PR. A genuine review FAIL preserves a WIP commit and offers explicit partial-ship, Feature Flow handoff, or abort choices. No spec or task-list generation — ideal for label changes, message additions, and other trivial tweaks.

<details>
<summary><strong>Other input modes</strong></summary>

```bash
# Feature Flow from a spec file
specify workflow run spec-kit-extended-flow \
  --input flow=feature \
  --input file="./specs/todo-api.md"

# Feature Flow from a GitHub issue
specify workflow run spec-kit-extended-flow \
  --input flow=feature \
  --input issue="42"

# Bugfix from plain text
specify workflow run spec-kit-bugfix-flow \
  --input spec="The login endpoint returns 500 when password is empty"

# Quick Flow from plain text
specify workflow run spec-kit-quick-flow \
  --input spec="Rename the login button label to Sign In"
```

When started from a GitHub issue, the workflow also:
1. Creates a `feature/42-<slug>` or `fix/42-<slug>` branch from the issue title
2. Cleans up temporary files after completion
3. Commits all changes and opens a pull request that closes the issue

Quick Flow creates the same branch naming and uses `chore:` as the commit prefix.
</details>

<details>
<summary><strong>Manual installation (granular control)</strong></summary>

If you prefer to install preset, extension, and workflows separately:

```bash
# 1. Install Spec-Kit's standard bug extension
specify extension add bug

# 2. Install preset (templates + scripts)
specify preset add --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/spec-kit-extended-flow.zip

# 2b. Install the analysis report preset (needs the project-owned catalog
#     registered, as in the Quickstart; it wraps speckit.analyze so the report is
#     persisted, and is separate because Spec-Kit allows only one command entry
#     per preset). Its priority must be lower than the main preset's so the wrap
#     is the outermost layer.
specify preset add analysis-report --priority 5

# 2c. Install the sub-agent delegation preset (same catalog requirement)
specify preset add sub-agent-delegation

# 3. Install extension (commands)
specify extension add extendedflow --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/spec-kit-extended-flow.zip

# 4. Install workflows
specify workflow add .specify/presets/spec-kit-extended-flow/workflows/workflow.yml
specify workflow add .specify/presets/spec-kit-extended-flow/workflows/feature-flow.yml
specify workflow add .specify/presets/spec-kit-extended-flow/workflows/bugfix-workflow.yml
specify workflow add .specify/presets/spec-kit-extended-flow/workflows/quick-flow.yml

# 5. Install the workflow functions (per-step model resolution)
specify workflow function add extendedflow --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/extendedflow-functions.zip

# Or install the complete bundle with a pinned version:
specify bundle install spec-kit-extended-flow --version 2.1.0
```
</details>

<details>
<summary><strong>Local development</strong></summary>

For development on a checkout of this repository, use the two-step process:

```bash
# 1. Install the extension locally (dev mode)
specify extension add --dev .

# 2. Install the bundle (extension is skipped as already installed)
specify bundle install .

# 3. Install the workflow functions (not part of the bundle)
specify workflow function add extendedflow --dev functions/extendedflow
```

**Why two steps?** When installing the bundle from a local path, Spec-Kit still resolves each declared component through its catalog stack (a local bundle source supplies only the manifest). Installing the extension with `--dev` first makes the bundler detect it as already present and skip it. With the [project-owned HTTPS catalog](#quickstart) registered, the normal one-line `specify bundle install spec-kit-extended-flow` works instead. See [Spec-Kit #3058](https://github.com/github/spec-kit/issues/3058) for the design rationale.
</details>

---

## Flows

Extended Flow is a family of composable flows. Each flow is a self-contained pipeline with its own steps and gates — but all flows share the same guard rails, documentation model, and issue-to-PR automation.

### Feature Flow

The SDD lifecycle for new features. Generates spec, plan, and tasks, runs a cross-artifact consistency analysis, implements them, iterates through Spec-Kit's standard implement/converge loop, reconciles documentation, and ships a PR. See [docs/flows.md](docs/flows.md#feature-flow-spec-kit-feature-flow) for the full diagram and step table.

### Bugfix Flow

A standard Spec-Kit bug lifecycle for surgical bugfixes. It uses `speckit.bug.assess`, `speckit.bug.fix`, and `speckit.bug.test`, with Extended Flow adding the assessment gate and issue-to-PR finish step. See [docs/flows.md](docs/flows.md#bugfix-flow) for the full diagram and step table.

### Quick Flow

A lightweight pipeline for trivial, well-defined changes. Produces a minimal plan that pauses at a human gate, then implements and uses a **self-fixing review** in a single pass. Its reviewer uses the approved plan as scope, so documented deferrals do not fail review. A genuine FAIL is resolved explicitly as partial ship, Feature Flow handoff, or abort. No spec or task-list. See [docs/flows.md](docs/flows.md#quick-flow) for the full diagram and step table.

---

## Reference

### Spec Input Parameters

Each flow accepts three input parameters. At least one must be provided. If multiple are provided, their contents are concatenated.

| Parameter | Type | Example | How it works |
|-----------|------|---------|--------------|
| `spec` | Plain text | `--input spec="Build a user auth system with OAuth"` | Passed directly to `speckit.specify` |
| `file` | File path | `--input file="./specs/feature.md"` | File content is read and passed as the spec |
| `issue` | Issue number | `--input issue="42"` | Issue title + body fetched via `gh` CLI |

**GitHub issues** require `gh` CLI installed and authenticated. **File input** must exist relative to your working directory.

### Individual Commands

Run these standalone outside the workflows:

| Command | Purpose |
|---------|---------|
| `/speckit.bug.assess` | Assess a bug report (provided by Spec-Kit's `bug` extension) |
| `/speckit.bug.fix` | Apply an assessed bug remediation (provided by Spec-Kit's `bug` extension) |
| `/speckit.bug.test` | Verify an assessed bug fix (provided by Spec-Kit's `bug` extension) |
| `/speckit.extendedflow.documentation` | Documentation reconciliation only |
| `/speckit.extendedflow.documentation-init` | Bootstrap documentation for an existing project |
| `/speckit.extendedflow.finish` | Cleanup, commit, and PR (post-implementation) |
| `/speckit.extendedflow.quick-plan` | Minimal plan for a trivial change (human-gated) |
| `/speckit.extendedflow.quick-implement` | Direct implementation for trivial changes |
| `/speckit.extendedflow.quick-review` | Self-fixing review (review + fix in one pass) |
| `/speckit.extendedflow.doc-check` | Lightweight documentation impact check |

For architecture, component map, design principles, and customization options, see [docs/reference.md](docs/reference.md).

---

## Operations

### Router Inputs

In addition to `spec`, `file`, `issue`, `integration`, `model_config`, `model`, and `reasoning_effort` (see [Per-step models](docs/reference.md#per-step-models)), the entry router (`spec-kit-extended-flow`) accepts:

| Parameter | Type | Default | How it works |
|-----------|------|---------|--------------|
| `flow` | String | `""` | Optional override: `feature`, `bugfix`, or `quick`. Empty auto-routes via the `decision` step. |
| `confidence_threshold` | String | `"0.8"` | Float in `[0.0, 1.0]`. Missing or `<=` confidence pauses at `route-gate`. |

Optional routing context is read safely from `docs/architecture/overview.md` and `AGENTS.md` when present (missing files are ignored). Auto-routing requires Spec-Kit `>=1.4.0` and the decision step (`specify workflow step add decision --from <release-zip>`).

### Prerequisites

Run these **before** the first workflow — they set up your project's foundation:

```bash
# 1. Initialize Spec-Kit (if not already done)
specify init

# 2. Establish project constitution (governing principles)
/speckit.constitution Create principles focused on code quality, testing standards, and performance

# 3. Tailor templates to your project (also handles the git-extension incompatibility)
/speckit.extendedflow.project-init

# 4. (Optional) Bootstrap documentation for existing projects
/speckit.extendedflow.documentation-init
```

The workflows assume your project is already initialized and has a constitution in place. The plan step infers tech stack/architecture from your existing project — no planning constraints input needed at runtime.

The installed flows require `python3` on `PATH`, not Bash or Unix utilities such as `jq`, `zip`, `sed`, or `find`. Issue-based runs also require authenticated `gh`, and issue branch creation requires `git`. Windows runtime execution has not been verified, so Windows support is not claimed.

`speckit.extendedflow.project-init` analyzes your codebase, generates project-specific template overrides, and **automatically disables spec-kit's git extension** to prevent the incompatibility described in [docs/troubleshooting.md](docs/troubleshooting.md#git-extension-compatibility).

For common issues, installation notes, and the git extension compatibility details, see [docs/troubleshooting.md](docs/troubleshooting.md). For release instructions, see [docs/releasing.md](docs/releasing.md).

---

## License

MIT
