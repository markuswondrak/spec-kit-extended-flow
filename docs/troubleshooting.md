# Troubleshooting

## Git Extension Compatibility

Extended Flow manages its own branch creation (issue-based naming: `feature/<issue>-<slug>`) and conflicts with spec-kit's built-in git extension, which uses sequential numbering (`001-<slug>`) via a `before_specify` hook.

`speckit.extendedflow.project-init` runs `specify extension disable git` automatically during setup and reports the outcome. You do not need to do this manually.

**Why this is necessary:**
- The git extension registers a mandatory `before_specify` hook (`speckit.git.feature`) that creates branches with sequential numbering
- Our workflows create branches with issue-based naming via `create-branch.py`
- On integrations that do not support the `EXECUTE_COMMAND` protocol (e.g., opencode), the mandatory hook causes the agent to hang waiting for a result that never comes
- Disabling the git extension eliminates the conflict and allows the workflows to manage branching consistently

**What you lose:**
- Auto-commits after each SDD step (optional and disabled by default anyway)
- `speckit.git.feature` command (our workflows handle branch creation instead)

**What you keep:**
- All core spec-kit commands (`speckit.specify`, `speckit.plan`, `speckit.tasks`, `speckit.implement`)
- All extended flow commands (`speckit.extendedflow.documentation`, `speckit.extendedflow.finish`, etc.)
- Issue-to-PR automation via the `finish` command

To re-enable the git extension later (if you stop using Extended Flow):
```bash
specify extension enable git
```

## Common Issues

**Workflow fails with "still reported remaining work":** `speckit.converge` kept appending tasks after the 5-iteration cap. Inspect the appended `## Phase N: Convergence` tasks in the feature's `tasks.md`, fix the underlying spec/plan/tasks gap, and re-run the Feature Flow. `check-converge.py` detects the append by hashing `tasks.md` before and after converge — see `scripts/check-converge.py`.

**Workflow stuck in loop:** Check `specify workflow status`. The cap of 5 iterations prevents infinite loops.

**Quick Flow fails after an interrupted run (`Feature directory already exists`):** `init-quick` is idempotent as of v0.16.1. Re-running Quick Flow for the same issue and title reuses the existing feature directory, rewrites `.specify/feature.json`, and clears stale `instruction.md`, `plan.md`, `review-findings-*.md`, and `doc-check.md` from the interrupted run. If you still see this error, upgrade the installed preset and extension. See `scripts/init-quick.py`.

**Quick Flow review returns FAIL:** The review agent writes its verdict and completes successfully, allowing the workflow to record it deterministically. Before the resolution gate, the flow creates a WIP commit so no choice strands an uncommitted diff. Choose `ship-partial` only when the remaining work is explicitly acceptable; it continues through doc-check and finish. Choose `escalate` to keep the committed branch and artifacts for Feature Flow. Choose `abort` to stop cleanly after preserving the work.

**Quick Flow review rejects an approved deferral:** Make sure the deferral is listed in the plan's `Deferred` or `Out of Scope` section. The reviewer uses the plan approved at the gate as its baseline, so those items do not count as missing implementation.

**Router fails in `validate-route`:** Check `--input flow` (must be empty, `feature`, `bugfix`, or `quick`) and `--input confidence_threshold` (must be a number between `0.0` and `1.0`). Invalid values abort before any decision call.

**Command step fails with an unknown `xf_model` or `xf_effort` filter:** The workflow functions are not installed; see the [Quickstart](../README.md#quickstart). Spec-Kit does not check filter names when a workflow is added, so this only shows when the first command step runs.

**Command step fails with `xf_model: Model config ...`:** `model.config.json` (or the file passed as `model_config`) is invalid: not JSON, not an object, an entry that is not an object, or a non-string `model` / `reasoning_effort`. Fix the file and re-run.

**Router decision step missing or incompatible:** Auto-routing requires [spec-kit-decision-step](https://github.com/markuswondrak/spec-kit-decision-step#installation).

**Router fails in `classify-flow` (backend / API key error, e.g. `jev backend requires an API key in environment variable 'TYPESAFE_API_KEY'`):** The `decision` step needs a configured backend and credentials — see [spec-kit-decision-step Troubleshooting](https://github.com/markuswondrak/spec-kit-decision-step#troubleshooting) and [Configuration](https://github.com/markuswondrak/spec-kit-decision-step#configuration-and-operations). To bypass auto-routing without configuring a decision backend, pass `--input flow=feature|bugfix|quick` (or run the child workflow directly).

**Workflow not found by ID:** Install it: `specify workflow add .specify/presets/spec-kit-extended-flow/workflows/workflow.yml` (and `feature-flow.yml` for the Feature Flow child workflow).

**GitHub issue not resolving:** Ensure `gh` CLI is installed and authenticated (`gh auth status`). The `issue` parameter only supports issues from the current repository (bare number, e.g., `42`). Cross-repo references and full URLs are not supported.

**Commands not appearing:** Ensure both the preset and extension are installed:
```bash
specify preset add --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/spec-kit-extended-flow.zip
specify extension add extendedflow --from https://github.com/markuswondrak/spec-kit-extended-flow/releases/latest/download/spec-kit-extended-flow.zip
```

**No spec created after specify step (specs/ is empty):** This happens when the git extension's `before_specify` hook tries to execute via `EXECUTE_COMMAND`, but the integration does not support it (e.g., opencode). The workflow includes a `verify-spec` safety net that catches this and aborts with a clear error. To fix: run `/speckit.extendedflow.project-init` (which disables the git extension), or manually run `specify extension disable git`. See [Git Extension Compatibility](#git-extension-compatibility) above.

## Installation Notes

`specify preset add --from` expects a ZIP package URL. The same applies to `specify extension add --from`. Do not pass the GitHub repository landing page URL — that downloads HTML, not a preset package.

Release packages are built as `dist/spec-kit-extended-flow.zip` by `python3 scripts/package-preset.py`, alongside the versioned extension, preset, and bundle archives under `catalog/artifacts/`. All of them are published as GitHub Release assets by the manually triggered `.github/workflows/release-preset.yml` workflow (see [docs/releasing.md](releasing.md)).
