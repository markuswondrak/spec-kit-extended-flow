# Reference

## Architecture

Extended Flow is delivered as **three artifacts bundled together** — a preset (templates + scripts + unattended runtime preamble), an extension (commands), and four workflows — following the Spec-Kit separation of concerns. The bundle also declares Spec-Kit's built-in `bug` extension (`bug` v1.0.0) as a dependency, so the standard bug commands install with it.

| Package | Manifest | Delivers | Installed via |
|---------|----------|----------|---------------|
| **Bundle** | `bundle.yml` | Two presets + Extension + `bug` extension + Workflows (meta-manifest) | `specify bundle install` |
| Preset | `preset.yml` | Templates, scripts, unattended runtime preamble | `specify preset add` |
| Preset | `presets/sub-agent-delegation/preset.yml` | Integration-agnostic sub-agent delegation preamble | `specify preset add` |
| Extension | `extension.yml` | Commands (agent prompts) | `specify extension add` |
| Workflow | `workflows/*.yml` | Step orchestration | `specify workflow add` |

Two presets are shipped because Spec-Kit allows a preset to declare a given command only once. The main preset prepends the unattended runtime preamble; the delegation preset prepends its own preamble to the same commands. Spec-Kit layers the two by preset priority (`spec-kit-extended-flow` = 10, `sub-agent-delegation` = 20), so the runtime preamble lands first and delegation second. This is the reason delegation is a separate preset rather than a second file in the main preset.

The bundle installs the `bug` dependency automatically. For a standalone workflow install, add it first with `specify extension add bug`.

This split exists because Spec-Kit's architecture reserves commands for extensions. Presets provide output formats; extensions provide agent behaviors. The bundle acts as a **facade** that composes all three into a single install operation while preserving the ability to install them individually for granular control.

### Key Design Principles

- **Deterministic safety.** Verdict extraction, input validation, conflict flagging, and format checks produce reproducible outcomes. When the pipeline passes, fails, or flags a conflict, you can understand why without reading source code.
- **Human gates as fallback, not requirement.** Every guard rail is deterministic and inspectable. Human gates are available but not required for correct results.
- **Never auto-resolve code-vs-docs conflicts.** The documentation reconciler flags contradictions for human resolution. This is a core invariant.
- **Single-responsibility inputs.** Each input parameter (`spec`, `file`, `issue`) has exactly one resolution strategy. No regex-based format detection, no guessing.

### Component Map

| Component | File | Role |
|-----------|------|------|
| Documentation agent | `commands/speckit.extendedflow.documentation.md` | Doc reconciliation agent prompt |
| Documentation init | `commands/speckit.extendedflow.documentation-init.md` | Doc bootstrap agent prompt |
| Project init | `commands/speckit.extendedflow.project-init.md` | Project analysis + template tailoring agent prompt |
| Finish agent | `commands/speckit.extendedflow.finish.md` | Cleanup, commit, PR agent prompt |
| Quick plan | `commands/speckit.extendedflow.quick-plan.md` | Minimal plan agent for trivial changes, reviewed at a human gate |
| Quick implement | `commands/speckit.extendedflow.quick-implement.md` | Direct implementation agent for trivial changes |
| Quick review | `commands/speckit.extendedflow.quick-review.md` | Self-fixing review agent (review + fix in one pass) |
| Doc check | `commands/speckit.extendedflow.doc-check.md` | Lightweight documentation impact check agent |
| Analysis report wrapper | `presets/analysis-report/commands/speckit.analyze.md` | Wraps `speckit.analyze` so its read-only report is persisted as `FEATURE_DIR/analysis.md` for the Feature Flow's analysis gate |
| Delegation preamble | `presets/sub-agent-delegation/commands/sub-agent-delegation.md` | Mechanism-neutral sub-agent delegation guidance, prepended to the parallelizable core commands |
| Review template | `templates/review-findings.md` | Structured review output format |
| Doc template | `templates/documentation.md` | Structured doc reconciliation format |
| Resolve spec | `scripts/resolve-spec.py` | Resolves `spec`/`file`/`issue` inputs (issue title, body, and comments) from the run directory and persists the result |
| Create branch | `scripts/create-branch.py` | Creates feature branch from the run's issue |
| Init quick | `scripts/init-quick.py` | Creates or reuses the Quick Flow feature directory and pointer |
| Preserve quick review | `scripts/preserve-quick-review.py` | Creates a WIP commit before a failed-review resolution choice |
| Verify spec | `scripts/verify-spec.py` | Validates spec file was created |
| Check converge | `scripts/check-converge.py` | Detects whether `speckit.converge` appended new tasks |
| Extract verdict | `scripts/extract-verdict.py` | Extracts the Quick Flow PASS/FAIL from the review filename |
| Resolve bug context | `scripts/resolve-bug-context.py` | Records the standard bug extension's active directory in `feature.json` |
| Check bug verdict | `scripts/check-bug-verdict.py` | Requires a `verified` result in the standard bug test report |
| Validate route | `scripts/validate-route.py` | Validates router `flow` / `confidence_threshold` inputs and safely loads optional `docs/architecture/overview.md` and `AGENTS.md` context |

### Downstream Runtime

Downstream workflows invoke the installed runtime scripts with `python3`, so Python 3 must be available on the downstream project's `PATH`. Windows runtime execution has not been verified; this change does not claim Windows support.

Shell steps pass only the engine-validated run id (`{{ context.run_id }}`) on the command line. The scripts read user input from `.specify/workflows/runs/<run_id>/inputs.json` and the resolved instruction from `.specify/workflows/runs/<run_id>/resolved-spec.txt`, so untrusted text is never interpreted by the shell.

## Customization

### Model and integration configuration

Every command step references the `integration` workflow input, which defaults to `"auto"`. Spec-Kit resolves `"auto"` automatically from `.specify/integration.json` (created by `specify init`), so the workflow dispatches to the AI the project was initialized with — no manual configuration needed.

**To override the integration per-run**, pass `--input integration=<key>`:

```bash
specify workflow run spec-kit-extended-flow --input integration=claude
```

#### Per-step models

Each command step resolves its `model` and `reasoning_effort` through two Spec-Kit workflow functions shipped in `functions/extendedflow/`:

```yaml
- id: plan
  command: speckit.plan
  model: "{{ 'plan' | xf_model(inputs) }}"
  reasoning_effort: "{{ 'plan' | xf_effort(inputs) }}"
```

For each field the first non-empty value wins:

1. The run input of the same name (`--input model=…`, `--input reasoning_effort=…`). It applies to every command step of the run.
2. The step's own entry in the model config.
3. The config's `default` entry.
4. The integration's agent default (no value is passed).

No fixed step list is maintained; config keys are simply the step ids in the flow.

The functions need Spec-Kit `>=1.4.0`. Bundles cannot ship workflow functions yet ([github/spec-kit#5831](https://github.com/github/spec-kit/issues/5831)), so install them once per project:

```bash
specify workflow function add extendedflow --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/extendedflow-functions.zip
```

Spec-Kit does not check filter names when a workflow is added; if the package is missing, the first command step fails with an unknown-filter error.

The config is a flat object keyed by workflow step id, each value an object with an optional `model` and an optional `reasoning_effort`:

```json
{
  "specify": { "model": "openai/gpt-5" },
  "plan":    { "model": "anthropic/claude-opus-4" },
  "tasks":   { "model": "openai/gpt-5-mini" }
}
```

The keys are the step ids used in the flow (see the workflow YAML for the exact ids, e.g. `specify`, `plan`, `implement`, `finish`). Any step you omit — and any extra key you add — is harmless: only ids a step actually reads have an effect, and everything else uses the agent default.

A top-level `default` entry applies one model to every command step that has no entry of its own. A step entry overrides it:

```json
{
  "default": { "model": "github-copilot/claude-haiku-5.5" },
  "plan":    { "model": "github-copilot/claude-opus-4.8" }
}
```

Within the config, a step's own entry beats `default`. An empty value counts as unset and falls through to the next source.

`reasoning_effort` sets the model's reasoning effort for one step and follows the same precedence:

```json
{
  "default": { "reasoning_effort": "low" },
  "plan":    { "model": "anthropic/claude-opus-4", "reasoning_effort": "high" }
}
```

The value is passed to Spec-Kit's per-step `reasoning_effort` setting unchanged. Spec-Kit checks it and the integration maps it to its CLI flag:

| Integration | Mapping | Accepted values |
|-------------|---------|-----------------|
| `copilot` | `--reasoning-effort` | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` |
| `codex` | `-c model_reasoning_effort=...` | Codex values |
| `claude` | `--effort` | `low`, `medium`, `high`, `xhigh`, `max` |
| others (e.g. `opencode`) | not mapped | the step fails before the CLI runs |

When `reasoning_effort` is unset everywhere, no flag is sent and behavior is unchanged. When it is set for an integration that does not map it, the step fails with a clear error. Remove the value or switch the step's integration. Mappings are owned by Spec-Kit; see its workflow reference for the current list.

The config file is chosen in this order:

1. The `model_config` input, when set (per-run override).
2. `./model.config.json` at the project root (permanent override that survives reinstall/update).
3. `model.config.json` shipped inside the installed preset (empty by default).

`model_config` is resolved relative to the project root.

**To override per-run**, point `model_config` at your file, or set one model or effort for every step:

```bash
specify workflow run spec-kit-extended-flow --input model_config=./my-models.json
specify workflow run spec-kit-extended-flow --input model=anthropic/claude-opus-4 --input reasoning_effort=high
```

**To customize permanently**, create `model.config.json` at your project root with just the steps you want to change. Do not edit the copy under `.specify/presets/` — reinstall overwrites it. A config that is missing entirely, or that omits a step, falls back to the agent default; a config that exists but is invalid JSON, not an object, or holds a non-string `model` or `reasoning_effort` fails the first command step with a clear `xf_model:` / `xf_effort:` error rather than silently misrouting.

> **Security:** The workflow functions read the config path in Python; it is never spliced into a shell command. Values in the config and run inputs are passed to the agent CLI as data. Function packages run Python inside the Spec-Kit process; review `functions/extendedflow/__init__.py` before installing.

> **Note:** Model overrides are passed through to the agent CLI (e.g. `opencode run -m <model>`). Support depends on the integration. The opencode integration forwards `-m` automatically; other integrations may ignore the model field.


### Analysis report

The `analysis-report` preset wraps Spec-Kit's standard `speckit.analyze` command so that its report is persisted to `FEATURE_DIR/analysis.md` — `FEATURE_DIR` being the feature directory the command already resolves, the one holding `spec.md`, `plan.md`, and `tasks.md`.

Core `analyze` is **strictly read-only**: it writes no file and its report exists only as transient agent output. The Feature Flow's `analyze-gate` therefore had nothing to review, and the cross-artifact consistency check — the last safety net before code is written — could not stop a run. The wrapper overrides the read-only constraint for exactly one write; every other file stays untouched.

The preset uses the **wrap** strategy rather than a third prepend layer, because the command's own contract has to change, and the wrap is composed as the outermost layer so the persistence instruction is the last thing the command reads. Two constraints follow:

- It must be installed at a **lower priority number** than `spec-kit-extended-flow` (the bundle pins it at `5`, against `10` and `20`), so the wrap encloses the unattended runtime preamble and the delegation preamble rather than the reverse.
- It is a **separate preset** because Spec-Kit allows a preset to declare a given command only once; `speckit.analyze` already carries prepend layers from the other two.

`analysis.md` is a run artifact: `finish` removes it with the rest of the feature directory, like `review-findings.md` and `doc-check.md`. It exists to be read at the gate, not to outlive the run. To opt out, remove the preset (`specify preset remove analysis-report`).

### Sub-agent delegation

The `sub-agent-delegation` preset prepends one mechanism-neutral preamble to the parallelizable core commands (`specify`, `plan`, `tasks`, `analyze`, `implement`, `checklist`, `clarify`, `taskstoissues`). When a command has independent work items, the preamble instructs the agent to dispatch each as a delegated sub-agent in an isolated context and collect the results before continuing.

The preset is **capability-first**. The preamble picks the mechanism from the delegation capability the session actually exposes — the tools it can call, or a sub-agent subcommand its backend documents — not from a lookup that could be stale. It must state the primitive it uses (or that none is available) before dispatching, so the choice shows up in the run output instead of staying implicit.

`.specify/integration.json` (the `default_integration` key, then `integration`) is read only to look up a hint row and to report which integration ran. The hint rows record known-good calling conventions for common backends:

| integration | delegation primitive (hint) |
|-------------|-----------------------------|
| `claude` | `Task` tool |
| `copilot` | `runSubagent` (VS Code) / Copilot CLI sub-agent |
| `opencode` | `task` tool with `subagent_type` |
| `pi` | `subagent` tool from the `pi-subagents` extension |

**The integration key never gates delegation.** A missing row never means sequential, and a present row never guarantees the primitive is available — a listed backend can have its sub-agent tool disabled, and most of the ~50 integrations have no row at all. Rows are hints, not a support matrix: add one only after exercising the primitive in a workflow-dispatched session.

If no delegation capability exists, the preamble falls back to **sequential execution in the same context**. Sequential execution is always correct, so a backend without a primitive degrades gracefully rather than emitting a mechanism it cannot perform. Delegation changes only *how* existing steps execute — the core command logic is unchanged, and sub-agents are never mandatory.

The preset is always-on once installed and self-degrading; there is no flag to enable it. To opt out, remove the preset (`specify preset remove sub-agent-delegation`) or omit it from the bundle install.

### Template overrides and stacking

Override templates and adjust review strictness by copying files to `.specify/templates/overrides/`. See [`preset.yml`](../preset.yml) for the full list of overridable templates.

Stack with other presets using priority ordering:

```bash
specify preset add healthcare-compliance --priority 10
specify preset add --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/spec-kit-extended-flow.zip --priority 5
```
