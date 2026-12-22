# Repo tests

A contributor runs the unittest suites and learns whether the change broke something that worked before.

## Sub-features

- `repo-suite` covers release, routing and contract tests in `tests/`.
- `skill-suites` covers the tests that ship inside seven skills.
- `compare` separates new failures from known ones.

## How to get to it (user POV)

- Run `python3 -B -m unittest discover -s tests -p "test_*.py"` from the repo root.
- Run the same command with `-s skills/<name>/tests`, or `-s skills/119-politics-longform-capcut/scripts/tests`.

## Driving it with verify_run.py

Preconditions:

- A fresh `launch`. `origin/main` exists in the checkout, or you pass `--base <ref>`.

- **All suites, change against base.** Run `"$V" tests --run "$RUN"`. Stdout has one line per suite and ends with `TESTS PASS new_failures=0`. The exit code is `1` when something new fails.
- **One suite in full.** Run `"$V" drive --run "$RUN" --label suite -- python3 -B -m unittest discover -s skills/top5isu-shorts/tests -p "test_*.py"`. Stderr ends with `OK`.

## Gotchas

- Known failures on `2b559bf` on the Mac mini: 8 in `tests/`, 7 in 119, 1 in 111 (`winreg` is Windows-only), 1 in 222mara (`fitz` is not installed). They come from the machine or from `main`, not from your change.
- The sandbox `TMPDIR` is a resolved path. With the default macOS `TMPDIR` (`/var` is a link to `/private/var`), 001, 110 and 119 show a few more failures.
- A test that fails in both places is not checked at all. If your change touches what it covers, read its log in the evidence folder.
- `pytest` is not installed. The suites use `unittest`.
- `tests` compares a test by name, so a renamed failing test counts as new.
