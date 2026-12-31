"""Pattern scan of the working files and of every blob and message in the git history.

python tools/security_scan.py [extra-word-to-forbid ...]
Extra words are matched case-insensitively and are never stored in the repository.
"""
import re
import subprocess
import sys

PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "API key": r"\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}|xox[abprs]-[A-Za-z0-9-]{10,})",
    "assigned secret": r"(?i)\b(?:password|passwd|secret|api_?key|token)\b\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']",
    "email address": r"\b[\w.+-]+@(?!users\.noreply\.github\.com|noreply\.github\.com|anthropic\.com)[\w-]+\.[A-Za-z]{2,}\b",
    "user home path": r"(?i)[a-z]:[\\/]+users[\\/]+\w+|/home/(?!runner)\w+",
}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def scan(label, text, patterns):
    return [f"{label}: {name}" for name, rx in patterns.items() if re.search(rx, text)]


def main():
    patterns = dict(PATTERNS)
    for i, word in enumerate(sys.argv[1:], 1):
        patterns[f"forbidden word #{i}"] = "(?i)" + re.escape(word)
    hits = []
    files = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0")
    files = [f for f in files if f]
    for path in files:
        with open(path, "rb") as handle:
            hits += scan(path, handle.read().decode("utf-8", "replace"), patterns)
    blobs = commits = 0
    for line in git("rev-list", "--objects", "--all").decode().splitlines():
        sha, _, path = line.partition(" ")
        kind = git("cat-file", "-t", sha).decode().strip()
        if kind == "tree":
            continue
        blobs += kind == "blob"
        commits += kind == "commit"
        hits += scan(f"history {sha[:8]} {path}", git("cat-file", "-p", sha).decode("utf-8", "replace"), patterns)
    print(f"Scanned {len(files)} files, {commits} commits, {blobs} historical blobs: {len(hits)} finding(s)")
    print("\n".join(hits))
    return bool(hits)


if __name__ == "__main__":
    sys.exit(main())
