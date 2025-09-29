#!/usr/bin/env python3
# server.py — top-level shim so you can run:  python3 server.py <prefix...>


def _main() -> int:
    # Defer import so this shim stays tiny and has no side effects on import.
    from qdfs.server import main as pkg_main
    pkg_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
