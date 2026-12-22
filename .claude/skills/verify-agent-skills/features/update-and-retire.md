# Update and retire skills

A maintainer ships a changed skill or disables one, and each runtime follows without losing anything that was there before.

## Sub-features

- `update` moves every runtime link to the new release.
- `retire` removes the link of a skill that is no longer enabled.
- `keep-user-folder` backs up a real folder that stands where a managed link belongs.

## How to get to it (user POV)

- Commit a change under `skills/`, then run the release flow again.
- Set `"enabled": false` in `manifests/skill-set.json`, commit, then run the release flow again.
- Activate on a machine that already has its own folder with a managed skill's name.

## Driving it with verify_run.py

Preconditions:

- A fresh `launch`.

- **First release.** Run `"$V" drive --run "$RUN" --label first -- bash -c 'python3 -B scripts/skill_release.py publish && python3 -B scripts/skill_release.py activate --target all'`. Exit code is `0`.
- **Change a skill.** Run `"$V" drive --run "$RUN" --label edit -- bash -c 'echo "<!-- verify marker -->" >> skills/idm/SKILL.md && git commit -qam "edit idm"'`. Exit code is `0`.
- **Release the change.** Run `"$V" drive --run "$RUN" --label second -- bash -c 'python3 -B scripts/skill_release.py publish && python3 -B scripts/skill_release.py activate --target all && python3 -B scripts/skill_release.py verify --target all'`. Stdout ends with `VERIFY PASS`, and all links in the state point at the new release.
- **See the change.** Run `"$V" drive --run "$RUN" --label see-change -- bash -c 'tail -n 1 "$HOME/.claude/skills/idm/SKILL.md"'`. Stdout has `<!-- verify marker -->`.
- **Disable a skill.** Run `"$V" drive --run "$RUN" --label disable -- python3 -c 'import json,pathlib,subprocess; p=pathlib.Path("manifests/skill-set.json"); d=json.loads(p.read_text()); [s.update(enabled=False) for s in d["skills"] if s["name"]=="idm"]; p.write_text(json.dumps(d,indent=2)); subprocess.run(["git","commit","-qam","retire idm"],check=True)'`. Exit code is `0`.
- **Release the removal.** Run `"$V" drive --run "$RUN" --label third -- bash -c 'python3 -B scripts/skill_release.py publish && python3 -B scripts/skill_release.py activate --target all && python3 -B scripts/skill_release.py verify --target all'`. The state has no `skills/idm` link in any runtime and still has `222mara`.
- **Place a user folder.** Run `"$V" drive --run "$RUN" --label user-folder -- bash -c 'rm "$HOME/.claude/skills/222mara" && mkdir "$HOME/.claude/skills/222mara" && echo mine > "$HOME/.claude/skills/222mara/SKILL.md"'`. The state shows `dir  .claude/skills/222mara`.
- **Activate over it.** Run `"$V" drive --run "$RUN" --label over-folder -- python3 -B scripts/skill_release.py activate --target claude`. Stdout has one `BACKUP` and one `LINKED` line for `222mara`.
- **Find the user's file.** Run `"$V" drive --run "$RUN" --label kept -- bash -c 'grep -lx mine "$HOME"/.claude/skills_backups/222mara_*/SKILL.md'`. Stdout has exactly one path.

## Gotchas

- Each update moves the old links into `skills_backups`, so several entries per skill are normal.
- Files changed in the release count: a retired skill lowers `files=` in `PUBLISH PASS`.
- Only links into the previous release are retired. An unmanaged folder with a retired skill's name stays.
