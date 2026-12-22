#!/usr/bin/env python3
"""Drive the agent-skills release CLI in a disposable HOME and keep the proof.

launch   clone the checkout (with uncommitted changes) into a sandbox
doctor   read-only check that a run is worth driving
drive    run one command in the sandbox and record it as evidence
tests    run every unittest suite on the change and on its base, report new failures
cleanup  delete the sandbox, keep the evidence
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import site
import stat
import subprocess
import sys
import tempfile
import time
import uuid

def find_source() -> Path:
    """Locate the agent-skills checkout: env override, the repo holding this skill, or the cwd's git root."""
    candidates = []
    if os.environ.get("AGENT_SKILLS_REPO"):
        candidates.append(Path(os.environ["AGENT_SKILLS_REPO"]).expanduser())
    candidates.append(Path(__file__).resolve().parents[4])
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode == 0:
        candidates.append(Path(top.stdout.strip()))
    for candidate in candidates:
        if (candidate / "scripts" / "skill_release.py").is_file():
            return candidate.resolve()
    sys.exit("agent-skills checkout not found: run from inside it (e.g. cd ~/agent-skills) or set AGENT_SKILLS_REPO")


SOURCE = find_source()
STATE = Path.home() / ".local" / "state" / "verify-agent-skills"
LIVE_POINTERS = (
    SOURCE.parent / "agent-skills-runtime" / "active.json",
    Path.home() / ".cache" / "22utube" / "agent-skills-runtime" / "active.json",
    Path("/Volumes/2pow/_LOCAL_WORK/22utube/22factory_20260628/00_mcp/skill-runtime/active.json"),
)
# Any of these would point the CLI back at a real runtime or change its behavior.
SCRUBBED_ENV = (
    "XDG_CACHE_HOME", "LOCALAPPDATA", "HERMES_HOME", "CODEX_HOME", "CLAUDE_CONFIG_DIR",
    "AGENT_SKILLS_TEST_ROOT_OVERRIDE", "AGENT_SKILLS_TEST_FAIL_LINK_AFTER",
)


def git(*args: str, cwd: Path = SOURCE, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(cwd), *args], input=data, check=True, stdout=subprocess.PIPE).stdout


def git_text(*args: str, cwd: Path = SOURCE) -> str:
    return git(*args, cwd=cwd).decode().strip()


def live_state() -> dict[str, str]:
    return {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "absent"
        for path in LIVE_POINTERS
    }


def clone(destination: Path, commit: str) -> None:
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(SOURCE), str(destination)], check=True)
    git("checkout", "-q", "--detach", commit, cwd=destination)
    git("config", "user.name", "verify-agent-skills", cwd=destination)
    git("config", "user.email", "verify@example.invalid", cwd=destination)


def overlay_uncommitted(repo: Path) -> list[str]:
    patch = git("diff", "--binary", "HEAD")
    if patch:
        git("apply", "--index", "--binary", "-", cwd=repo, data=patch)
    for raw in filter(None, git("ls-files", "-o", "--exclude-standard", "-z").split(b"\0")):
        relative = os.fsdecode(raw)
        if (SOURCE / relative).is_dir():
            continue
        (repo / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / relative, repo / relative, follow_symlinks=False)
    git("add", "-A", cwd=repo)
    changed = git_text("diff", "--cached", "--name-only", cwd=repo).splitlines()
    if changed:
        git("commit", "-q", "-m", "verify: uncommitted changes", cwd=repo)
    return changed


def sandbox_env(run: dict) -> dict[str, str]:
    sandbox = Path(run["sandbox"])
    env = {key: value for key, value in os.environ.items() if key not in SCRUBBED_ENV}
    env.update(
        HOME=str(sandbox / "home"),
        AGENT_SKILLS_2POW_MIRROR_ROOT=str(sandbox / "mirror"),
        # User-installed packages (PIL) live under the real HOME and must stay importable.
        PYTHONUSERBASE=site.getuserbase(),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
    )
    return env


def load(run_id: str) -> dict:
    path = STATE / run_id / "run.json"
    if not path.is_file():
        raise SystemExit(f"unknown run: {run_id} (expected {path})")
    return json.loads(path.read_text(encoding="utf-8"))


def launch(args: argparse.Namespace) -> int:
    run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    sandbox = Path(tempfile.mkdtemp(prefix="verify-agent-skills-")).resolve()
    evidence = STATE / run_id / "evidence"
    evidence.mkdir(parents=True)
    head = git_text("rev-parse", "HEAD")
    run = {"run_id": run_id, "source": str(SOURCE), "source_head": head, "sandbox": str(sandbox),
           "evidence": str(evidence), "live": live_state()}
    # Written before the clone so a failed launch can still be cleaned up.
    record = STATE / run_id / "run.json"
    record.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(f"RUN {run_id}", flush=True)
    (sandbox / "home").mkdir()
    repo = sandbox / "agent-skills"
    clone(repo, head)
    changed = [] if args.committed_only else overlay_uncommitted(repo)
    run.update(overlay=changed, commit=git_text("rev-parse", "HEAD", cwd=repo))
    record.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(f"SANDBOX {sandbox}\nEVIDENCE {evidence}\nCOMMIT {run['commit']} (source HEAD {head})")
    for path in changed:
        print(f"OVERLAY {path}")
    print("READY")
    return 0


def doctor(args: argparse.Namespace) -> int:
    run = load(args.run)
    sandbox = Path(run["sandbox"])
    repo = sandbox / "agent-skills"
    results: list[tuple[str, bool, str]] = [("sandbox", (repo / "scripts/skill_release.py").is_file(), str(sandbox))]
    if results[0][1]:
        commit = git_text("rev-parse", "HEAD", cwd=repo)
        dirty = git_text("status", "--porcelain", cwd=repo)
        cli = subprocess.run([sys.executable, "-B", "scripts/skill_release.py", "--help"], cwd=repo,
                             env=sandbox_env(run), capture_output=True, text=True)
        source_head = git_text("rev-parse", "HEAD")
        results += [
            ("clone clean", not dirty, dirty or commit),
            ("release CLI starts", cli.returncode == 0, cli.stderr.strip() or "publish, activate, verify"),
            ("source HEAD unchanged since launch", source_head == run["source_head"], source_head),
        ]
    live = live_state()
    moved = [path for path, digest in run["live"].items() if live.get(path) != digest]
    results.append(("live release pointers unchanged", not moved, ", ".join(moved) or f"{len(live)} checked"))
    for name, passed, detail in results:
        print(f"{'ok  ' if passed else 'FAIL'} {name}: {detail}")
    healthy = all(passed for _, passed, _ in results)
    print("DOCTOR PASS" if healthy else "DOCTOR FAIL")
    return 0 if healthy else 1


def state_after(sandbox: Path) -> str:
    lines = []
    for label, root in (("published", sandbox / "agent-skills-runtime"),
                        ("cache", sandbox / "home/.cache/22utube/agent-skills-runtime"),
                        ("mirror", sandbox / "mirror")):
        active = root / "active.json"
        release = json.loads(active.read_text(encoding="utf-8"))["release_id"] if active.is_file() else "none"
        lines.append(f"active {label}: {release}")
    home = sandbox / "home"
    for target in (".codex", ".claude", ".hermes"):
        for folder in ("skills", "skills_backups"):
            root = home / target / folder
            depth = ("*", "*/*") if target == ".hermes" and folder == "skills" else ("*",)
            for path in sorted(item for pattern in depth for item in root.glob(pattern)):
                if path.is_symlink():
                    lines.append(f"link {path.relative_to(home)} -> {os.readlink(path)}")
                elif depth == ("*",) or path.parent != root:
                    lines.append(f"dir  {path.relative_to(home)}")
    return "\n".join(lines) + "\n"


def drive(args: argparse.Namespace) -> int:
    run = load(args.run)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise SystemExit("drive needs a command after --")
    if not re.fullmatch(r"[a-z0-9-]+", args.label):
        raise SystemExit("label must be lowercase letters, digits and hyphens")
    sandbox, evidence = Path(run["sandbox"]), Path(run["evidence"])
    if not (sandbox / "agent-skills").is_dir():
        raise SystemExit(f"sandbox is gone: {sandbox}")
    env = sandbox_env(run)
    env["SANDBOX"] = str(sandbox)
    completed = subprocess.run(command, cwd=sandbox / "agent-skills", env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
    number = len(list(evidence.glob("[0-9][0-9]-*.txt"))) + 1
    proof = evidence / f"{number:02d}-{args.label}.txt"
    proof.write_text(
        f"$ {subprocess.list2cmdline(command)}\nexit: {completed.returncode}\n"
        f"commit: {git_text('rev-parse', 'HEAD', cwd=sandbox / 'agent-skills')}\n"
        f"--- stdout\n{completed.stdout}--- stderr\n{completed.stderr}--- state after\n{state_after(sandbox)}",
        encoding="utf-8",
    )
    print(completed.stdout, end="")
    print(completed.stderr, end="", file=sys.stderr)
    print(f"EXIT {completed.returncode}\nPROOF {proof}")
    return completed.returncode


def run_suite(repo: Path, suite: str, env: dict[str, str]) -> dict:
    # Private HOME and TMPDIR per suite, so suites running side by side share nothing writable.
    scratch = Path(tempfile.mkdtemp(dir=Path(env["HOME"]).parent, prefix="suite-"))
    (scratch / "home").mkdir()
    (scratch / "tmp").mkdir()
    completed = subprocess.run(
        ["nice", "-n", "10", sys.executable, "-B", "-m", "unittest", "discover", "-s", suite, "-p", "test_*.py"],
        cwd=repo, env={**env, "HOME": str(scratch / "home"), "TMPDIR": str(scratch / "tmp")},
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    output = completed.stdout + completed.stderr
    ran = re.search(r"^Ran (\d+) tests?", output, re.M)
    return {"ran": int(ran.group(1)) if ran else 0, "output": output,
            "broken": sorted(set(re.findall(r"^(?:FAIL|ERROR): (.+)$", output, re.M))),
            "crashed": ran is None}


def tests(args: argparse.Namespace) -> int:
    run = load(args.run)
    sandbox, evidence = Path(run["sandbox"]), Path(run["evidence"])
    repo, base_repo = sandbox / "agent-skills", sandbox / "base"
    base = git_text("rev-parse", args.base) if args.base else git_text("merge-base", "HEAD", "origin/main")
    if base_repo.exists():
        git("checkout", "-q", "--detach", base, cwd=base_repo)
    else:
        clone(base_repo, base)
    jobs = []
    for side, root in (("change", repo), ("base", base_repo)):
        found = [root / "tests", *root.glob("skills/*/tests"), *root.glob("skills/*/scripts/tests")]
        jobs += [(side, root, path.relative_to(root).as_posix()) for path in found if any(path.glob("test_*.py"))]
    # The 001 suite takes longest, so it starts first on both sides.
    jobs.sort(key=lambda job: "001short" not in job[2])
    env = sandbox_env(run)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        outcomes = dict(zip([(side, suite) for side, _, suite in jobs],
                            pool.map(lambda job: run_suite(job[1], job[2], env), jobs)))
    report, regressions = [f"change {run['commit']}  base {base}"], 0
    for suite in sorted({suite for _, suite in outcomes}):
        after, before = outcomes.get(("change", suite)), outcomes.get(("base", suite))
        if after is None:
            report.append(f"REMOVED {suite}")
            regressions += 1
            continue
        known = set(before["broken"]) if before else set()
        new = [name for name in after["broken"] if name not in known]
        crashed = after["crashed"] and not (before and before["crashed"])
        regressions += len(new) + crashed
        report.append(f"{'NEW FAILURES' if new or crashed else 'ok'} {suite}: ran {after['ran']} "
                      f"(base {before['ran'] if before else 0}), already failing {len(known & set(after['broken']))}, "
                      f"new {len(new)}, fixed {len(known - set(after['broken']))}")
        report += [f"  NEW {name}" for name in new]
    report.append(f"TESTS {'FAIL' if regressions else 'PASS'} new_failures={regressions}")
    for (side, suite), outcome in outcomes.items():
        (evidence / f"tests-{side}-{suite.replace('/', '_')}.log").write_text(outcome["output"], encoding="utf-8")
    text = "\n".join(report) + "\n"
    (evidence / "tests-summary.txt").write_text(text, encoding="utf-8")
    print(text + f"PROOF {evidence / 'tests-summary.txt'}")
    return 1 if regressions else 0


def cleanup(args: argparse.Namespace) -> int:
    run = load(args.run)
    sandbox = Path(run["sandbox"])
    if not sandbox.name.startswith("verify-agent-skills-"):
        raise SystemExit(f"refusing to delete unexpected path: {sandbox}")
    if sandbox.is_dir():
        # Activated releases are read-only; only directories need write permission to be emptied.
        for root, _, _ in os.walk(sandbox):
            os.chmod(root, os.stat(root).st_mode | stat.S_IRWXU)
        shutil.rmtree(sandbox)
    proofs = sorted(path.name for path in Path(run["evidence"]).iterdir())
    print(f"REMOVED {sandbox}\nEVIDENCE {run['evidence']} files={len(proofs)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    command = commands.add_parser("launch")
    command.add_argument("--committed-only", action="store_true", help="ignore uncommitted changes")
    command.set_defaults(handler=launch)
    for name, handler in (("doctor", doctor), ("drive", drive), ("tests", tests), ("cleanup", cleanup)):
        command = commands.add_parser(name)
        command.add_argument("--run", required=True, help="run id printed by launch")
        command.set_defaults(handler=handler)
        if name == "drive":
            command.add_argument("--label", required=True)
            command.add_argument("command", nargs=argparse.REMAINDER)
        if name == "tests":
            command.add_argument("--base", help="ref to compare with (default: merge base with origin/main)")
            command.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
