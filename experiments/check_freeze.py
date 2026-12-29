"""Offline integrity check. No application imports, inference or dataset access."""
from pathlib import Path
import subprocess

FROZEN = "76bf75e8a5d2b8b4303c77bf4518988b5dba4e54"
ROOT = Path(__file__).resolve().parents[1]
SCOPE = ("intentdiff", "tests", "requirements.txt", "requirements-minilm.txt", "data/catalogue.json")


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT, text=True).strip()


def check():
    files = git("ls-tree", "-r", "--name-only", FROZEN, "--", *SCOPE).splitlines()
    if not files:
        raise SystemExit("No frozen files found")
    staged = git("diff", "--no-ext-diff", "--cached", "--name-status", FROZEN, "--", *SCOPE)
    working = git("diff", "--no-ext-diff", "--name-status", FROZEN, "--", *SCOPE)
    extra = git("ls-files", "--others", "--exclude-standard", "--", *SCOPE)
    if staged or working or extra:
        raise SystemExit(f"Freeze mismatch\nIndex: {staged}\nWorktree: {working}\nExtra: {extra}")
    return f"PASS: {len(files)} frozen files match {FROZEN} in index and worktree"


if __name__ == "__main__":
    print(check())
