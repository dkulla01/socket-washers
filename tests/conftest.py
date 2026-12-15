import pytest


def _openscad_available() -> bool:
    try:
        from socket_washers.openscad import find_openscad
    except ImportError:
        return False
    try:
        find_openscad(None)
    except Exception:
        return False
    return True


# Marks tests that need a real OpenSCAD install; they're skipped without one.
needs_openscad = pytest.mark.skipif(
    not _openscad_available(), reason="OpenSCAD not found"
)
