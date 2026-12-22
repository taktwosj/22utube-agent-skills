# Release guards

The release CLI refuses unsafe input, and a failed activation leaves the earlier release in use.

## Sub-features

- `dirty` refuses to publish uncommitted work.
- `override` refuses test-only path flags.
- `rollback` restores links and the active release when activation fails.
- `tamper` reports a release file that was changed after activation.

## How to get to it (user POV)

- Run `publish` with uncommitted files in the checkout.
- Run `activate --cache-root <path>`.
- Run `activate --target all` while the mirror cannot be written.
- Edit a file through a runtime link, then run `verify`.

## Driving it with verify_run.py

Preconditions:

- A fresh `launch`.

- **First release.** Run `"$V" drive --run "$RUN" --label first -- bash -c 'python3 -B scripts/skill_release.py publish && python3 -B scripts/skill_release.py activate --target all'`. Exit code is `0`.
- **Dirty publish.** Run `"$V" drive --run "$RUN" --label dirty -- bash -c 'touch skills/idm/stray.md; python3 -B scripts/skill_release.py publish; rc=$?; rm skills/idm/stray.md; exit $rc'`. Exit code is `1`, stderr is `ERROR refusing to publish dirty repository`.
- **Path override.** Run `"$V" drive --run "$RUN" --label override -- bash -c 'python3 -B scripts/skill_release.py activate --cache-root "$SANDBOX/other" --dry-run'`. Exit code is `1`, stderr has `test-only root overrides require`.
- **Failed activation.** Run `"$V" drive --run "$RUN" --label rollback -- bash -c 'echo "<!-- next -->" >> skills/idm/SKILL.md && git commit -qam next && python3 -B scripts/skill_release.py publish && AGENT_SKILLS_2POW_MIRROR_ROOT=/dev/null/mirror python3 -B scripts/skill_release.py activate --target all'`. Exit code is `1`, stdout has `ROLLBACK` lines. In the state, `active published` is new, while `active cache`, `active mirror` and all links are still the first release.
- **Earlier release still works.** Run `"$V" drive --run "$RUN" --label after-rollback -- python3 -B scripts/skill_release.py verify --target all`. Stdout ends with `VERIFY PASS` for the first release.
- **Tampered file.** Run `"$V" drive --run "$RUN" --label tamper -- bash -c 'f="$HOME/.claude/skills/idm/SKILL.md"; chmod u+w "$f"; echo x >> "$f"; python3 -B scripts/skill_release.py verify --target claude'`. Exit code is `1`, stderr is `ERROR release file hash mismatch: skills/idm/SKILL.md`.

## Gotchas

- Four of these steps are meant to exit `1`: dirty, override, rollback and tamper. Do not run this file under `set -e`.
- Keep the tamper step last. The changed cache release cannot be activated again.
- All runtimes link to one cache release, so tampering through Claude breaks `verify` for every target.
