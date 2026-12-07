#!/usr/bin/env bash
# Repository compliance check (DECISIONS D-024, plan §19 M12).
# Exit code 0 = all hard checks passed. Remote checks are reported as SKIP when no remote exists.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2

fail=0
pass() { printf 'PASS  %s\n' "$1"; }
bad()  { printf 'FAIL  %s\n' "$1"; fail=1; }
skip() { printf 'SKIP  %s\n' "$1"; }

MAX_REPO_BYTES=$((10 * 1024 * 1024))
MAX_FILE_BYTES=$((500 * 1024))

# 1. Tracked working-tree size
total=0
large=""
while IFS= read -r -d '' f; do
  [ -f "$f" ] || continue
  s=$(wc -c < "$f" | tr -d ' ')
  total=$((total + s))
  if [ "$s" -gt "$MAX_FILE_BYTES" ]; then large="$large\n  $f ($s bytes)"; fi
done < <(git ls-files -z)
if [ "$total" -lt "$MAX_REPO_BYTES" ]; then pass "tracked files total ${total} bytes (< 10 MB)"; else bad "tracked files total ${total} bytes (>= 10 MB)"; fi
if [ -z "$large" ]; then pass "no tracked file > 500 KB"; else bad "tracked files > 500 KB:$(printf "$large")"; fi

# 2. Git object store size (packed + loose)
git count-objects -vH | sed 's/^/      /'

# 3. Forbidden tracked paths
forbidden=$(git ls-files | grep -E '(^|/)(node_modules|\.venv|venv|dist|build|coverage|htmlcov|playwright-report|test-results)/|(^|/)\.env(\.[^/]*)?$|\.(mp4|mov|zip|dump|sqlite|db)$' | grep -vE '(^|/)\.env\.example$' || true)
if [ -z "$forbidden" ]; then pass "no forbidden paths tracked"; else bad "forbidden paths tracked:"; echo "$forbidden" | sed 's/^/  /'; fi

# 4. Secret patterns in tracked files (this script excluded)
secrets=$(git ls-files -z | grep -zv '^scripts/verify_submission.sh$' | xargs -0 grep -nIE \
  'sk-ant-[A-Za-z0-9_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|xox[baprs]-[A-Za-z0-9-]{10,}' 2>/dev/null || true)
if [ -z "$secrets" ]; then pass "no secret patterns in tracked files"; else bad "possible secrets:"; echo "$secrets" | sed 's/^/  /'; fi

# 5. Branches
branches=$(git branch --list --format='%(refname:short)')
if [ "$branches" = "main" ]; then pass "local branches: main only"; else printf 'INFO  local branches:\n%s\n' "$(echo "$branches" | sed 's/^/  /')"; fi
if git remote get-url origin >/dev/null 2>&1; then
  heads=$(git ls-remote --heads origin 2>/dev/null | awk '{print $2}')
  if [ "$heads" = "refs/heads/main" ]; then pass "remote heads: refs/heads/main only"; else bad "remote heads are not exactly main:"; echo "$heads" | sed 's/^/  /'; fi
else
  skip "no 'origin' remote configured (remote branch check not run)"
fi

exit "$fail"
