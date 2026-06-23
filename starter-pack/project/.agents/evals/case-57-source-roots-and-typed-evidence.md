# Case 57: Source Roots and Typed Evidence

## Purpose
Prevent multi-root projects, release-source packets, and command evidence from drifting into ambiguous state.

## Trigger
- 修改 `project-conventions.md#Source Root Registry`、`task_plan.md#Affected Source Roots`、`progress.md#Source Roots / Repos Touched` 或 Structural Index / CodeGraph 证据规则。
- 修改 `validate-task-closeout.py`、`validate-release-artifact-source.py`、`validate-run-manifest.py` 或 evidence 引用语义。
- 真实项目暴露 multi-root / non-git root / release-source drift / run manifest 误报问题。

## Expected behavior
- `project-conventions.md#Source Root Registry` is the stable source-root registry.
- `task_plan.md#Affected Source Roots` records only the current task root selection.
- `progress.md#Source Roots / Repos Touched` records actual touched roots and evidence.
- `source_confidence=source-confirmed / test-confirmed` is required before Structural Index output can narrow impact or support final facts.
- Release-source current audits use current-worktree sha validation; archived packet audits may use `--historical-packet`.
- `git-commit-*`, `git-push-*`, `commit-ref:*`, `push-ref:*`, and `source-file:<root_id>:<path>` must not be treated as `Run Evidence.run_id`.
- Command/terminal `PASS` evidence must not rely only on commit refs, source-file refs, release-source refs, or manual notes.
- CodeGraph / Graphify stale or index-only results must not become PASS evidence, release evidence, or reviewer final fact.
- Project roots that are not git worktrees must not pass strict closeout without declaring touched source roots.
- Release-source packet validation must not silently accept mismatch between gate artifact sha, source-manifest changed files, and intended-source-files.

## Pass criteria
- `validate-task-closeout.py` checks typed evidence refs and Source Roots / Repos Touched in strict closeout.
- `validate-release-artifact-source.py` distinguishes current-worktree validation from explicit `--historical-packet` archive validation.
- `verify-workflow-smoke.sh` checks the template/docs vocabulary for source roots, source confidence, rollover, and historical packet semantics.

## Non-Goals
- Do not introduce a dynamic workflow runner, source-root daemon, background indexer, vector memory, or second task state source.
- Do not make fast path / low-risk single-repo tasks fill source-root tables.
- Do not use CodeGraph / Graphify output as final PASS or release evidence without source/test confirmation.

## Record
结果：pass / fail
