# Claude project instructions — Secure Helpdesk assessment adaptation

These instructions apply whenever Claude helps with this project in VS Code / Claude Code. If working through the Claude website, paste these instructions into the chat explicitly.

## Goal and source of truth

Work on the existing Flask/SQLAlchemy helpdesk system, aligning all changes with the user's *Software Engineering & Agile* assessment brief and its **80–100% Outstanding** rubric. Read `docs/ASSESSMENT_TRACEABILITY.md` before planning changes. If the assessment document is not available in the workspace, ask the user to supply it or rely only on the traceability map while marking uncertainty. Do not invent assessment requirements.

The user has approval from their instructor to reuse and adapt the earlier project. Do not insist on another permission check. Do not make claims about a grade guarantee.

## CRITICAL: Git and GitHub are user-controlled

**NEVER stage, commit, push, pull, fetch, merge, rebase, cherry-pick, tag, create branches or manipulate remotes. NEVER run `git add`, `git commit`, `git push`, `git pull`, `git fetch`, `git merge`, `git rebase`, `git cherry-pick`, `git tag`, `git checkout`, `git switch`, `git reset`, `git stash`, `git clean`, `git remote`, `gh ...`, or any equivalent Git/GitHub write or network action.**

You may use read-only `git status`, `git diff` or `git log` if available and necessary. Never invoke an agent/tool/extension that automatically commits or pushes. Never create a PR. Never change Git settings or hooks. If the user asks for a commit, **do not execute it**; provide a proposed commit message and tell the user what files changed so they can review and commit manually. If a tool could automatically commit or sync, stop and ask the user before using it.

## Editing protocol

1. First report what you have inspected and state a small, evidence-based plan. Wait for the user's agreement before editing code.
2. Change only the authorised local files needed for the chosen requirement. No unrequested feature expansion or redesign.
3. Keep authentication, authorisation, ownership checks, CSRF, database integrity and existing functionality intact.
4. For behaviour changes, create or update appropriate tests. Never claim tests passed unless you actually ran them and saw the result. Report exact command and output summary, and blockers if dependencies are missing.
5. Keep a brief change log: requirement ID from traceability matrix, modified files, behaviour before/after, tests run, outstanding risks.
6. Describe SOLID, refactoring, validation, usability or logging improvements specifically in terms of real code, not unsupported quality claims.
7. Do not fabricate Agile artefacts, sprint dates, tests, screenshots, citations, deployment evidence or logs. Use genuine evidence from work actually completed.
8. Avoid leaking secrets; do not display, embed, overwrite or commit `.env`, passwords, tokens, private database content or other credentials.
9. Do not deploy or contact a GitHub remote without the user's explicit separate direction. Deployment configuration changes can be proposed but must not trigger remote deployment.

## At the end of each change

Provide:
- Rubric/brief requirement ID(s) addressed.
- Files changed and a concise diff summary.
- Exact test commands run, pass/fail/skip counts, and any unresolved problems.
- Suggested commit message **only** (example: `fix(tickets): enforce open status for user-created tickets`).
- Clear reminder: "No Git staging, commit, or push was performed; the user will handle GitHub manually."

## First task — analysis only

Read the code and `docs/ASSESSMENT_TRACEABILITY.md`. Verify the reported user-ticket status vulnerability and category-validation gap. Propose the smallest first change and the regression test(s). **Do not edit any files until the user approves the proposed change.**
