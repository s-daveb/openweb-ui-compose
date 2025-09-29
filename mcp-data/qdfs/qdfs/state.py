from __future__ import annotations
import os
import sys
from typing import List, Dict, Tuple

# process-local state
ALLOWED_PREFIXES: List[str] = []
EXPORTED_RES: Dict[str, Tuple[str, str]] = {}  # uri -> (mime, text)


def get_exported_res() -> Dict[str, Tuple[str, str]]:
    global EXPORTED_RES
    return EXPORTED_RES


def normalize_path(p: str) -> str:
    return os.path.abspath(os.path.expanduser(p))


def set_allowed_prefixes(prefixes: List[str]) -> None:
    global ALLOWED_PREFIXES
    # ALLOWED_PREFIXES = prefixes
    ALLOWED_PREFIXES = [normalize_path(p)
                        for p in prefixes if os.path.exists(p)]
    print(f"found {len(ALLOWED_PREFIXES)} valid prefixes", file=sys.stderr)


def get_allowed_prefixes() -> List[str]:
    global ALLOWED_PREFIXES
    return list(ALLOWED_PREFIXES)


def ensure_within(path: str) -> str:
    """Ensure 'path' is under one of ALLOWED_PREFIXES;
    return normalized path or raise."""
    path = normalize_path(path)
    for root in ALLOWED_PREFIXES:
        if os.path.commonpath([path, root]) == root:
            return path
    raise ValueError(f"Path outside allowed prefixes: {path}")
