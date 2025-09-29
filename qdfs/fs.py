from __future__ import annotations
import fnmatch
import mimetypes
import os
import re
from typing import Callable, Iterable, Any, Dict, List, Optional, Tuple
from . import state

_IGNORE_DIRS = {".git", ".hg", ".svn",
                "__pycache__", ".mypy_cache", ".tox",
                ".venv", "node_modules", "build"}

def _walk_files(
    roots: Optional[Iterable[str]] = None,
    show_dotfiles: bool = False,
    show_source_control: bool = False,
) -> List[str]:
    """
    Return a flat list of files under the given roots.
    - Skips dot-directories/files unless show_dotfiles=True
    - Prunes common junk dirs for speed
    """
    roots = list(roots or state.get_allowed_prefixes())
    out: List[str] = []
    seen: set[str] = set()

    for root in roots:
        if not root:
            continue
        base = os.path.basename(root.rstrip(os.sep))
        if not show_dotfiles and base.startswith("."):
            continue

        if os.path.isfile(root):
            if show_dotfiles or not base.startswith("."):
                if root not in seen:
                    out.append(root)
                    seen.add(root)
            continue

        if not os.path.isdir(root):
            continue

        for dirpath, dirnames, filenames in os.walk(root):
            # prune dot-dirs & junk in-place to avoid descending
            if not show_dotfiles:
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]

            if not show_source_control:
                dirnames[:] = [d for d in dirnames if d not in _IGNORE_DIRS]

            # collect files
            for name in filenames:
                if not show_dotfiles and name.startswith("."):
                    continue
                full = os.path.join(dirpath, name)
                if full not in seen:
                    out.append(full)
                    seen.add(full)

    return out


def _safe_read_text(path: str, max_bytes: int = 5 * 1024 * 1024) -> str:
    with open(path, "rb") as f:
        data = f.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"File too large (>{max_bytes} bytes): {path}")
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc, errors="replace")
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _guess_mime(path: str) -> str:
    mt, _ = mimetypes.guess_type(path)
    return mt or "text/plain"



def _make_matcher(pattern: Optional[str], case_sensitive: bool) -> Callable[[str], bool]:
    if not pattern:
        return lambda _name: True
    pat = pattern if case_sensitive else pattern.lower()
    is_glob = any(ch in pat for ch in "*?[]")

    if is_glob:
        if not case_sensitive:
            def _m(name: str) -> bool:
                return fnmatch.fnmatch(name.lower(), pat)
        else:
            def _m(name: str) -> bool:
                return fnmatch.fnmatch(name, pat)
    else:
        if not case_sensitive:
            def _m(name: str) -> bool:
                return pat in name.lower()
        else:
            def _m(name: str) -> bool:
                return pat in name
    return _m

def _is_abs_path(raw: str) -> bool:
    if not raw:
        return False
    if raw.startswith("~"):
        return True
    return os.path.isabs(raw) or bool(os.path.splitdrive(raw)[0])

def _resolve_roots(raw: str) -> List[str]:
    if raw.startswith("~"):
        return [state.normalize_path(raw)]
    if _is_abs_path(raw):
        return [state.ensure_within(raw)]
    prefixes = state.get_allowed_prefixes()
    if not prefixes:
        raise ValueError("No allowed prefixes configured.")
    return [os.path.join(p, raw) if raw else p for p in prefixes]

def _scan_dir_node(
    root: str,
    match: Callable[[str], bool],
    *,
    show_dotfiles: bool,
    show_source_control: bool,
    include_dirs: bool,
    max_bytes_per_file: int,
) -> Tuple[bool, Dict[str, Any]]:
    children: List[Dict[str, Any]] = []
    try:
        with os.scandir(root) as it:
            for entry in it:
                name = entry.name
                if not show_dotfiles and name.startswith("."):
                    continue
                if (not show_source_control and
                    entry.is_dir(follow_symlinks=False) and
                    name in _IGNORE_DIRS):
                    continue

                full = entry.path
                if entry.is_dir(follow_symlinks=False):
                    child_has, child = _scan_dir_node(
                        full, match,
                        show_dotfiles=show_dotfiles,
                        show_source_control=show_source_control,
                        include_dirs=include_dirs,
                        max_bytes_per_file=max_bytes_per_file,
                    )
                    if child_has or (include_dirs and match(name)):
                        children.append(child)
                else:
                    if match(name):
                        try:
                            content = _safe_read_text(full, max_bytes=max_bytes_per_file)
                        except Exception:
                            content = ""
                        children.append({
                            "type": "file",
                            "name": name,
                            "path": state.normalize_path(full),
                            "content": content,
                        })
    except Exception:
        # unreadable dir -> treat as no matches
        pass

    has_any = bool(children) or (include_dirs and match(os.path.basename(root.rstrip(os.sep))))
    node: Dict[str, Any] = {
        "type": "dir",
        "name": os.path.basename(root.rstrip(os.sep)) or root,
        "path": state.normalize_path(root),
        "children": children,
    }
    return has_any, node


# ---- Public ops used by server tools ----
def list_allowed_prefixes() -> List[str]:
    return state.get_allowed_prefixes()


def search_filename(query: str,
                    show_dotfiles: bool,
                    show_source_control: bool) -> List[str]:
    query = (query or "").strip()
    files = _walk_files(state.get_allowed_prefixes(),
                        show_dotfiles, show_source_control)
    out: List[str] = []
    is_glob = any(ch in query for ch in "*?[]")
    qlower = query.lower()
    for p in files:
        name = os.path.basename(p)
        if ((is_glob and fnmatch.fnmatch(name, query)) or
           (not is_glob and qlower in name.lower())):
            out.append(state.normalize_path(p))
    return out


def read_dir(path: str,
             show_dotfiles: bool = False,
             show_source_control: bool = False) -> List[Dict[str, str]]:
    entries: List[Dict[str, str]] = []
    with os.scandir(path) as it:
        for entry in it:
            if not show_dotfiles and entry.name.startswith("."):
                continue
            if not show_source_control and entry.name in _IGNORE_DIRS:
                continue
            kind = "file"
            if entry.is_dir(follow_symlinks=False):
                kind = "dir"
            elif entry.is_symlink():
                kind = "symlink"
            entries.append({
                "name": entry.name,
                "path": state.normalize_path(entry.path),
                "type": kind,
            })
    return entries


def list_directory(path: str,
                   show_dotfiles: bool = False,
                   show_source_control: bool = False
                   ) -> Dict[str, List[Dict[str, str]]]:
    results: Dict[str, List[Dict[str, str]]] = {}

    raw = (path or "").strip()
    is_abs = False

    if raw[0] == '~':
        raw = state.normalize_path(raw)
        is_abs = True
    else:
        is_abs = os.path.isabs(raw) or bool(os.path.splitdrive(raw)[0])

    if not is_abs:
        prefixes = state.get_allowed_prefixes()
        if not prefixes:
            raise ValueError("No allowed prefixes configured.")
        for root in prefixes:
            target = os.path.join(root, raw) if raw else root
            if os.path.isdir(target):
                results[target] = \
                    read_dir(target, show_dotfiles, show_source_control)
    else:

        # Absolute: enforce containment (if you want the guard), then list
        target = state.ensure_within(raw)
        if os.path.isdir(target):
            results[target] = \
                read_dir(target, show_dotfiles, show_source_control)

    if not results:
        raise ValueError(f"Could not find directory: {path!r}")

    return results


def read_file(path: str, max_bytes: int = 5 * 1024 * 1024) -> Dict[str, Any]:
    real = state.ensure_within(path)
    if not os.path.isfile(real):
        raise ValueError(f"Not a file: {real}")
    text = _safe_read_text(real, max_bytes=max_bytes)
    return {"path": real, "mime": _guess_mime(real), "content": text}


def search_content(
    pattern: str,
    regex: bool = True,
    case_sensitive: bool = False,
    max_bytes_per_file: int = 2 * 1024 * 1024,
) -> List[Dict[str, Any]]:
    flags = 0 if case_sensitive else re.IGNORECASE
    rx: Optional[re.Pattern[str]] = re.compile(pattern, flags) \
        if regex else None
    results: List[Dict[str, Any]] = []

    for p in _walk_files(state.get_allowed_prefixes()):
        try:
            text = _safe_read_text(p, max_bytes=max_bytes_per_file)
        except Exception:
            continue
        hits = []
        for i, line in enumerate(text.splitlines(), 1):
            try:
                if regex:
                    if rx and rx.search(line):
                        hits.append({"line": i, "text": line})
                else:
                    hay = line if case_sensitive else line.lower()
                    needle = pattern if case_sensitive else pattern.lower()
                    if needle in hay:
                        hits.append({"line": i, "text": line})
            except Exception:
                continue
        if hits:
            results.append({"path": p, "matches": hits})
    return results

def list_tree(
    path: str = "",
    pattern: Optional[str] = None,
    *,
    case_sensitive: bool = False,
    show_dotfiles: bool = False,
    show_source_control: bool = False,
    include_dirs: bool = True,
    max_bytes_per_file: int = 256 * 1024,
) -> Dict[str, Dict[str, Any]]:

    raw = (path or "").strip()
    roots = _resolve_roots(raw)
    match = _make_matcher(pattern, case_sensitive)

    result: Dict[str, Dict[str, Any]] = {}
    for r in roots:
        if os.path.isdir(r):
            has, node = _scan_dir_node(
                r, match,
                show_dotfiles=show_dotfiles,
                show_source_control=show_source_control,
                include_dirs=include_dirs,
                max_bytes_per_file=max_bytes_per_file,
            )
            if has:
                result[r] = node

    if not result:
        raise ValueError(f"No matches under: {path!r} (pattern={pattern!r})")
    return result


def load_files_as_resources(paths: List[str]) -> List[Dict[str, Any]]:
    already_exported = state.get_exported_res()
    exported: List[Dict[str, Any]] = []
    for raw in paths:
        real = state.ensure_within(raw)
        if not os.path.isfile(real):
            raise ValueError(f"Not a file: {real}")
        text = _safe_read_text(real)
        mime = _guess_mime(real)
        uri = f"mcp+qdfs://resource/{len(already_exported)+1}"
        already_exported[uri] = (mime, text)
        exported.append({
            "name": os.path.basename(real),
            "path": real,
            "uri": uri,
            "mime": mime,
            "size_bytes": len(text.encode('utf-8', errors='replace')),
        })
    return exported


def fetch_exported_resource(uri: str) -> Dict[str, Any]:
    alreadY_exported = state.get_exported_res()
    if uri not in alreadY_exported:
        raise ValueError(f"Unknown resource URI: {uri}")
    mime, text = alreadY_exported[uri]
    return {"uri": uri, "mime": mime, "content": text}
