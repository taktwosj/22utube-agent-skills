# Legacy install

`install.sh` copies the enabled skills into each runtime with a marker file, and `verify.sh` compares the copies with the checkout. `docs/` and the git hooks still use this path. `README.md` uses the release flow.

## Sub-features

- `dry-run` lists the planned copies.
- `install` copies skills and enables the auto-sync git hooks.
- `verify` compares hashes and markers.
- `only` reinstalls one skill and backs up the old copy.

## How to get to it (user POV)

- Run `bash scripts/install.sh --target all`, or `bash scripts/update.sh`, which pulls first.
- Run `bash scripts/verify.sh --target all`.
- Commit or merge with `core.hooksPath` set to `.githooks`.

## Driving it with verify_run.py

Preconditions:

- A fresh `launch`. Do not activate a release in the same sandbox.

- **Preview.** Run `"$V" drive --run "$RUN" --label install-dry -- bash scripts/install.sh --target all --dry-run`. Stdout has `DONE install target=all dry_run=True`, and the state lists no `dir` or `link`.
- **Install.** Run `"$V" drive --run "$RUN" --label install -- bash scripts/install.sh --target all --prune`. Stdout has `DONE install target=all dry_run=False`. The state lists each enabled skill as `dir` in all three runtimes.
- **Verify the copies.** Run `"$V" drive --run "$RUN" --label verify-copies -- bash -c 'bash scripts/verify.sh --target all > "$SANDBOX/verify.log"; grep -c "^SHA256" "$SANDBOX/verify.log"; ! grep -E "^FAIL (missing|marker|target)" "$SANDBOX/verify.log"'`. Exit code is `0` and stdout is `24`: 8 skills in 3 runtimes, none missing or different.
- **Compare repo rules with the base.** Run `"$V" drive --run "$RUN" --label repo-rules -- bash scripts/verify.sh --target repo`. On `2b559bf` this exits `1` with `VERIFY FAIL errors=15 warnings=6`. A change must not add a `FAIL` line to those 15.
- **Reinstall one.** Run `"$V" drive --run "$RUN" --label only -- bash scripts/install.sh --target claude --only idm`. Stdout has one `BACKUP` and one `SYNCED` line, both for `idm`.

## Gotchas

- `verify.sh` is red on `main`: it rejects absolute paths and secret-like file names that the repo already contains. Judge the `FAIL` lines, not the exit code.
- `install.sh` sets `core.hooksPath`, after which every commit that touches skills installs again. In the sandbox this affects the clone only.
- The two install methods exclude each other. `skill_release.py verify` rejects copies, and `install.sh` moves release links to the backup folder.
- `update.sh` runs `git pull`. In the sandbox its origin is the local checkout, so this map does not cover it.
