# agent-skills verification map

The maintained source for verifying what users of this repo can do. Read this index, then follow the matching feature file.

## Baseline preconditions

- `V` and `RUN` are set as in [SKILL.md](../SKILL.md), and `"$V" doctor --run "$RUN"` prints `DOCTOR PASS`.
- Each feature file starts from a fresh `launch`. Do not chain files in one sandbox.
- Commands run in order. Later steps rely on earlier ones.

## Driving conventions

- Every command is literal and runs from the repo root.
- `idm` and `222mara` are sample skills because they are small and enabled for all three targets. Use the skill you changed instead when it is enabled in `manifests/skill-set.json`.
- Edits inside `drive` change the sandbox clone only.

## Proof and skip reporting

- Cite the `PROOF` path of each step.
- Report a step you could not run with its command and the unmet precondition. Do not count it as verified through another path.

## Which file for which change

| Changed | Drive |
| --- | --- |
| `skills/<name>/` | release-flow, repo-tests |
| `manifests/` | release-flow, update-and-retire, repo-tests |
| `scripts/skill_release.py` | release-flow, update-and-retire, release-guards, repo-tests |
| `scripts/install.sh`, `verify.sh`, `update.sh`, `.githooks/` | legacy-install, repo-tests |

## Features

- [Release flow](./release-flow.md): publish, activate and verify a release for every runtime.
- [Update and retire skills](./update-and-retire.md): ship a changed skill, remove one, keep a user's own folder.
- [Release guards](./release-guards.md): refusals and rollback.
- [Legacy install](./legacy-install.md): copy-based `install.sh` and `verify.sh`.
- [Repo tests](./repo-tests.md): unittest suites compared with their base.
