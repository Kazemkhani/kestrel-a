#!/usr/bin/env bash
# Installs a git pre-commit hook that runs the guard before every commit.
# If git's core.hooksPath points elsewhere, that hook must chain to .git/hooks/pre-commit
# for this one to run: the script says so.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
hook="$(git rev-parse --git-dir)/hooks/pre-commit"
mkdir -p "$(dirname "$hook")"
cat > "$hook" <<'HOOK'
#!/usr/bin/env bash
# Installed by scripts/install-hooks.sh: run the guard on tracked and staged files.
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
cd "$(git rev-parse --show-toplevel)" || exit 1
if [ -x .venv/bin/python ]; then exec .venv/bin/python scripts/guard.py; fi
exec uv run --quiet python scripts/guard.py
HOOK
chmod +x "$hook"
hooks_path="$(git config --get core.hooksPath || true)"
if [ -n "$hooks_path" ]; then
  echo "Note: core.hooksPath is set to $hooks_path; that hook must call .git/hooks/pre-commit for the guard to run."
fi
echo "HOOK INSTALLED"
