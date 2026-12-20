## Application Building Context

Read the following files in order before implementing or making any architectural decision:

1. `context/project-overview.md` — product definition, goals, features, and scope
2. `context/architecture.md` — system structure, boundaries, storage model, and invariants
3. `context/ui-context.md` — theme, colors, typography, and component conventions
4. `context/code-standards.md` — implementation rules and conventions
5. `context/ai-workflow-rules.md` — development workflow, scoping rules, and delivery approach
6. `context/progress-tracker.md` — current phase, completed work, open questions, and next steps

Then read the feature spec you were given from `context/specs/` (the full order is in `context/specs/00-build-plan.md`).

Rules:

- Work on only the requested feature unit. Do not go beyond its scope.
- Plan first (inspect existing code, list affected files), then implement.
- Update `context/progress-tracker.md` when a unit starts, when its state changes, and when it finishes.
- If implementation changes the architecture, scope, or standards documented in the context files, update the relevant file before continuing.
- Next.js and library versions change fast. Check the installed version's docs before using an API from memory.
- Run every check in the spec's "Verify when done" list. Finish with: what changed, files changed, checks passed or failed, anything left.
