import re, subprocess, pathlib, sys

base = "origin/main"
files = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=ACMRT", base, "--", "*.md"], text=True).splitlines()
untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", "*.md"], text=True).splitlines()
link_ref_def_re = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+\S+(?:\s+<!--\s*markdownlint-disable-line\s+MD013\s*-->)?$")
link_ref_def_cont_re = re.compile(r"^\s{2,}\.\./\.\./\.\./")
bad = []
for rel in sorted(set(files + untracked)):
    p = pathlib.Path(rel)
    if not p.is_file():
        continue
    in_fence = False
    for idx, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or s.startswith("|") or "http://" in line or "https://" in line or link_ref_def_re.match(line) or link_ref_def_cont_re.match(line):
            continue
        if len(line) > 80:
            bad.append(f"{rel}:{idx} ({len(line)} > 80): {line[:90]}")
if bad:
    print("MD013 violations found:", file=sys.stderr)
    for b in bad[:50]:
        print(" ", b, file=sys.stderr)
    sys.exit(1)
print(f"MD013 OK ({len(set(files + untracked))} changed .md files checked)")
