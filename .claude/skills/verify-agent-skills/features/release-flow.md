# Release flow

A maintainer turns the current commit into an immutable release, and Codex, Claude and Hermes then read every enabled skill from it.

## Sub-features

- `publish` writes a release named after the commit.
- `activate` links each enabled skill into the three runtimes and copies the release to the 2pow mirror.
- `verify` checks hashes, links and the mirror, and runs the skills' own self-checks.
- `dry-run` prints the plan without writing.
- `single-target` activates one runtime or only the mirror.

## How to get to it (user POV)

- Run the three commands under `Release Flow` in `README.md`.
- Add `--dry-run` to `publish` or `activate`.
- Pass `--target codex`, `claude`, `hermes` or `2pow` in place of `all`.

## Driving it with verify_run.py

Preconditions:

- A fresh `launch`. No release exists in the sandbox.

- **Preview publish.** Run `"$V" drive --run "$RUN" --label publish-dry -- python3 -B scripts/skill_release.py publish --dry-run`. Stdout has `DRYRUN PUBLISH`, and the state shows `active published: none`.
- **Publish.** Run `"$V" drive --run "$RUN" --label publish -- python3 -B scripts/skill_release.py publish`. Stdout has `PUBLISH PASS` with the sandbox commit as `release_id`.
- **Activate one runtime.** Run `"$V" drive --run "$RUN" --label activate-codex -- python3 -B scripts/skill_release.py activate --target codex`. The state lists links under `.codex/skills` only, and `active mirror: none`.
- **Activate all.** Run `"$V" drive --run "$RUN" --label activate -- python3 -B scripts/skill_release.py activate --target all`. Stdout has `MIRROR PASS` and `ACTIVATE PASS`. Published, cache and mirror show the same release.
- **Verify.** Run `"$V" drive --run "$RUN" --label verify -- python3 -B scripts/skill_release.py verify --target all --self-check`. Stdout ends with `MIRROR VERIFY PASS` and `VERIFY PASS`. `119-politics-longform-capcut` and `spine-script-119` print `SELF_CHECK PASS` once per runtime.
- **Read through the runtime.** Run `"$V" drive --run "$RUN" --label read-back -- bash -c 'for d in .codex/skills .claude/skills .hermes/skills/workflow; do git show HEAD:skills/idm/SKILL.md | cmp - "$HOME/$d/idm/SKILL.md" && echo "same $d"; done'`. Stdout has three `same` lines.

## Gotchas

- `SELF_CHECK SKIP` means that the skill ships no `scripts/self-check.sh`. It is not a failure and not a proof.
- Hermes groups skills by category: `idm` is under `.hermes/skills/workflow`, not `22utube`.
- Folders under `skills/` that are missing from `manifests/skill-set.json` (110, 111, 112) are not released. A change there never reaches a runtime.
- Without the sandbox, the mirror defaults to the real 2pow volume whenever it is mounted.
