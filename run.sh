#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")" && pwd)"
venv_dir="$project_dir/.venv"
env_file="$project_dir/.env"

# Load only the Gemini key from the ignored project-local environment file.
# Do not source the file: environment files must never execute shell commands.
if [ -z "${GEMINI_API_KEY:-}" ] && [ -f "$env_file" ]; then
  while IFS= read -r env_line; do
    case "$env_line" in
      GEMINI_API_KEY=*)
        GEMINI_API_KEY="${env_line#GEMINI_API_KEY=}"
        GEMINI_API_KEY="${GEMINI_API_KEY%$'\r'}"
        export GEMINI_API_KEY
        break
        ;;
    esac
  done < "$env_file"
fi

if [ ! -x "$venv_dir/bin/python" ]; then
  python3.11 -m venv "$venv_dir"
fi

"$venv_dir/bin/python" -m pip install --disable-pip-version-check --requirement "$project_dir/requirements.txt"

exec "$venv_dir/bin/python" -m uvicorn resono_clipper.app:app \
  --app-dir "$project_dir/src" \
  --host "${RESONO_HOST:-127.0.0.1}" \
  --port "${RESONO_PORT:-8765}"
