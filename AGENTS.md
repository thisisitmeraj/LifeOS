# LifeOS — Agent Operating Instructions

## Context loading

- Read `docs/HANDOFF.md` and `docs/TASKS.md` before starting work.

- Consult `docs/KNOWN_ISSUES.md` before debugging.

- Read relevant sections of `docs/PROJECT_CONTEXT.md` and `docs/DECISIONS.md` when needed.

- Avoid repeatedly scanning the entire repository.

## Development rules

- Preserve the original project scope and architecture.

- Follow existing security, privacy and approval-first requirements.

- Prefer simple, maintainable implementations.

- Do not introduce dependencies without justification and approval.

- Keep ingestion and retrieval local by default. Use the source permissions and external AI approval rules in `docs/PROJECT_CONTEXT.md`.

- Never commit secrets or personal data.

- Never commit or push without owner approval.

## Token efficiency

- Minimize unnecessary tool calls and explanations.

- Inspect only relevant files.

- Reuse existing implementations and tests.

- Run targeted checks during development. At checkpoints, verify the changes and reuse recorded successful checks for unchanged code.

- Use parallel agents only for independent tasks with clear file ownership.

- Load skills when they apply to the task. If an approval blocks one action, continue independent work.

## Debugging protocol

- Reproduce the issue and identify its root cause.

- Apply the smallest correct fix.

- After two failed attempts, reassess the approach.

- After three failed attempts, document the blocker and continue independent work where possible.

- Record recurring errors and proven solutions in KNOWN_ISSUES.md.

## Persistent memory

Update `docs/HANDOFF.md` after every meaningful development task with the following:

- Current goal and progress.

- Relevant files.

- Changes made.

- Tests and results.

- Failed approaches and reasons.

- Blockers.

- Exact next action.

Update `docs/TASKS.md` when task status changes.

## Completion criteria

- Implementation and relevant tests must pass.

- Preserve existing functionality.

- Update documentation accurately.

- Never mark a milestone DONE without owner acceptance.

- Never claim unverified work is complete.
