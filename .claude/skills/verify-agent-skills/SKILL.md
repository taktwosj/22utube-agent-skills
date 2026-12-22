---
name: verify-agent-skills
description: Verify changes to the agent-skills repo by driving its real release CLI (scripts/skill_release.py publish, activate, verify) in a disposable HOME, plus the legacy install.sh/verify.sh path and the unittest suites compared with their base. Use after editing skills/, manifests/, scripts/ or tests/ here, before a commit or PR, or when asked to prove that a skill release works. Never touches the live runtimes.
---

# Verify agent-skills

This repo ships skills to Codex, Claude and Hermes. Its user surface is a short-lived CLI: `scripts/skill_release.py`. There is no server and no port. The helper `scripts/verify_run.py` in this skill clones the checkout, including uncommitted changes, into a sandbox and runs the CLI there with `HOME` and the 2pow mirror redirected. The commands are the same ones the README gives users.

**Never run `publish`, `activate` or `install.sh` outside the sandbox to verify something.** On the Mac mini `activate --target all` rewrites `~/.claude/skills`, `~/.codex/skills`, `~/.hermes/skills` and `/Volumes/2pow/.../skill-runtime`. Another sync (ZSkillSync) manages those folders now.

Shell variables do not survive between tool calls. Set both at the start of each call, from the repo root:

```bash
V="$PWD/.claude/skills/verify-agent-skills/scripts/verify_run.py"; RUN=<id printed by launch>
```

Run from inside the checkout (`cd ~/agent-skills`). If this skill came from the shared skill sync rather than the repo, point `V` at the synced copy instead, e.g. `~/.claude/skills/verify-agent-skills/scripts/verify_run.py`; the helper finds the repo from the current folder or `AGENT_SKILLS_REPO`.

## Launch

```bash
"$V" launch                    # HEAD plus uncommitted and untracked files
"$V" launch --committed-only   # HEAD only
```

It takes about a second. Ready means the last line is `READY`. Keep the id from the `RUN` line. Each `OVERLAY` line is an uncommitted file that went into the test commit; check that your change is listed. Needs Python 3.10+ and git, no install step. Every launch gets its own sandbox, so runs can go side by side.

Later edits in the checkout do not reach a running sandbox. Launch again after each edit.

## Doctor

```bash
"$V" doctor --run "$RUN"
```

Read-only. Ends with `DOCTOR PASS` when the sandbox exists, its clone is clean, the CLI starts, the source HEAD has not moved, and the live `active.json` files are the same as at launch. Run it first when anything looks off. If `live release pointers unchanged` fails, find out who changed them before you continue: this helper never writes there, but another session might.

## Drive

```bash
"$V" drive --run "$RUN" --label publish  -- python3 -B scripts/skill_release.py publish
"$V" drive --run "$RUN" --label activate -- python3 -B scripts/skill_release.py activate --target all
"$V" drive --run "$RUN" --label verify   -- python3 -B scripts/skill_release.py verify --target all --self-check
```

`drive` runs one command from the root of the clone and returns that command's exit code. Use `bash -c '...'` for pipes and redirects, in single quotes so that `$HOME` and `$SANDBOX` expand inside the sandbox.

Pick the recipes for your change from [features/README.md](features/README.md). Then run the suites:

```bash
"$V" tests --run "$RUN"
```

This takes about 45 seconds. Some tests fail on a clean `main` on macOS, so the result that counts is `TESTS PASS new_failures=0`: nothing fails on your change that passes on its merge base with `origin/main`.

## Evidence

Proof goes to `~/.local/state/verify-agent-skills/<RUN>/evidence/`:

- `NN-<label>.txt` for each `drive`: command, exit code, clone commit, stdout, stderr, then the resulting state (active release in each store, every runtime link and backup).
- `tests-summary.txt` and one full log per suite and side.

Standards:

- Drive the CLI commands users run. Do not use `--runtime-root`, `--cache-root` or `AGENT_SKILLS_TEST_*`; they are test-only.
- A `PASS` line is not enough. Read a changed file back through the runtime link, for example `$HOME/.claude/skills/<skill>/SKILL.md`.
- For a refusal or a rollback, show the error, the non-zero exit, and that the earlier release still verifies.
- `--dry-run` of `publish` and `activate` prints a plan and writes nothing. It does not prove that activation works.
- Report the paths you did not drive. Windows scripts (`*.ps1`), the real 2pow volume and the live runtimes are never covered here.

## Cleanup

```bash
"$V" cleanup --run "$RUN"
```

Deletes only that run's sandbox and keeps its evidence. Run it after failed attempts too. No processes stay behind.
