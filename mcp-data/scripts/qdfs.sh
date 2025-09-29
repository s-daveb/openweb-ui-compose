#!/bin/sh

pip install /app/mcp-data/qdfs

LIST_FILE=/app/user-data/repos.list
BASE=/app/user-data/repos

if [ ! -f "$LIST_FILE" ]; then
  echo "repos.list not found at $LIST_FILE"
  exit 1
fi

# Build args: prefix each entry with /app/user-data/repos/
DIRS=$(while IFS= read -r line; do
  case "$line" in
    ''|\#*) continue ;;  # skip blanks and comments
    *) printf '%s/%s ' "$BASE" "$line" ;;
  esac
done < "$LIST_FILE")

# Run mcpo with expanded directories
exec mcpo --host 0.0.0.0 --port 8000 --server-type stdio -- python -m qdfs $DIRS "$@"
