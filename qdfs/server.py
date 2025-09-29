#!/usr/bin/env python3
from __future__ import annotations
import argparse
import os
import sys
from typing import List, Dict, Any

from fastmcp import FastMCP  # FastMCP 2.x
from .state import set_allowed_prefixes
from . import fs

mcp = FastMCP("quick-and-dirty-fs")


# ---- Tools (thin wrappers around library) ----
@mcp.tool
def list_allowed_prefixes() -> List[str]:
    """List filesystem prefixes (directories) the server will operate within."""
    return fs.list_allowed_prefixes()


@mcp.tool
def list_dir(path: str,
             show_dotfiles: bool = True,
             show_source_control: bool = False)\
                -> Dict[str, List[Dict[str, str]]]:
    """List files and directories at a specific path"""
    return fs.list_directory(path, show_dotfiles, show_source_control)


@mcp.tool
def search_filename(query: str,
                    show_dotfiles: bool = True,
                    show_source_control: bool = False) -> List[str]:
    """Search for files by name under allowed prefixes.
    Supports glob and substring."""
    return fs.search_filename(query, show_dotfiles, show_source_control)


@mcp.tool
def read_file(path: str, max_bytes: int = 5 * 1024 * 1024) -> Dict[str, Any]:
    """Read a file at a given path (must be under an allowed prefix)."""
    return fs.read_file(path, max_bytes=max_bytes)


@mcp.tool
def search_content(
    pattern: str,
    regex: bool = True,
    case_sensitive: bool = False,
    max_bytes_per_file: int = 2 * 1024 * 1024,
):
    """Search file contents for a pattern (regex by default)."""
    return fs.search_content(
        pattern, regex=regex, case_sensitive=case_sensitive, max_bytes_per_file=max_bytes_per_file
    )

@mcp.tool
def list_tree(path: str = "",
         pattern: str = "",
         case_sensitive: bool = False,
         show_dotfiles: bool = False,
         show_source_control: bool = False,
         include_dirs: bool = True,
         max_bytes_per_file: int = 262144) -> Dict[str, Dict[str, Any]]:
    """Return a hierarchical tree of matching files/dirs (with file content)."""
    return fs.list_tree(
        path=path,
        pattern=(pattern or None),
        case_sensitive=case_sensitive,
        show_dotfiles=show_dotfiles,
        show_source_control=show_source_control,
        include_dirs=include_dirs,
        max_bytes_per_file=max_bytes_per_file,
    )


@mcp.tool
def load_files_as_resources(paths: List[str]):
    """Load one or more files as ephemeral 'resources' for other MCP clients/servers."""
    return fs.load_files_as_resources(paths)


@mcp.tool
def fetch_exported_resource(uri: str):
    """Fetch an ephemeral resource previously created by load_files_as_resources()."""
    return fs.fetch_exported_resource(uri)


# ---- CLI / stdio bootstrap ----
def _parse_args(argv: List[str]) -> List[str]:
    ap = argparse.ArgumentParser(description="FastMCP FS server over stdio.")
    ap.add_argument("prefix", nargs="+", help="Allowed directory prefixes (or files).")
    args = ap.parse_args(argv)
    valid = [p for p in (os.path.abspath(os.path.expanduser(x)) for
             x in args.prefix) if os.path.exists(p)]
    if not valid:
        print("No valid prefixes.", file=sys.stderr)
        sys.exit(2)
    return valid


def main() -> None:
    set_allowed_prefixes(_parse_args(sys.argv[1:]))
    mcp.run()  # STDIO by default


if __name__ == "__main__":
    main()
