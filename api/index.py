"""AdVisor Backend: Vercel Serverless ASGI Entrypoint.

Pre-loads bundled libgomp shared library (from scikit-learn/scipy manylinux wheels)
when running in minimal Linux serverless environments so LightGBM initializes cleanly,
defaults SQLite to writable /tmp storage on Vercel when DATABASE_URL is unset,
and exposes the FastAPI ASGI `app`.
"""

import ctypes
import glob
import os
from pathlib import Path
import sys


def _preload_libgomp() -> None:
    """Locate and globally load libgomp.so.1 from installed wheels on Linux."""
    if sys.platform != "linux":
        return
    try:
        ctypes.CDLL("libgomp.so.1", mode=ctypes.RTLD_GLOBAL)
        return
    except OSError:
        pass

    search_roots = list(sys.path)
    patterns = (
        "scikit_learn.libs/libgomp*.so*",
        "scipy.libs/libgomp*.so*",
        "lightgbm/lib/libgomp*.so*",
        "**/libgomp*.so*",
    )
    for root in search_roots:
        if not root or not os.path.isdir(root):
            continue
        for pattern in patterns[:3]:
            for match in glob.glob(os.path.join(root, pattern)):
                try:
                    ctypes.CDLL(match, mode=ctypes.RTLD_GLOBAL)
                    return
                except OSError:
                    continue


# Ensure repo root is on sys.path
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# Default to writable /tmp SQLite on Vercel serverless when DATABASE_URL is not configured
if os.environ.get("VERCEL") and not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:////tmp/advisor.db"

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

_preload_libgomp()

from backend.app.db.session import Base, engine  # noqa: E402
from backend.app.main import app  # noqa: E402

# Ensure tables exist even if ASGI lifespan is bypassed by serverless cold starts
Base.metadata.create_all(bind=engine)
