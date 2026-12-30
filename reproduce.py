"""Build all figure inputs and check them against the published version."""

from pathlib import Path
import hashlib, sys, subprocess, os

root = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Use Python without -O so that all checks run.")
for key in [
    "OMP_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
]:
    os.environ[key] = "1"
for line in (root / "inputs.sha256").read_text().splitlines():
    sha, name = line.split()
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != sha:
        raise ValueError(name)
for name in ["fetch", "simulate", "contributions", "check_response", "another_response", "annual", "accuracy", "compare", "text_checks", "export", "verify", "tablecheck"]:
    print(f"Running {name}", flush=True)
    subprocess.run([sys.executable, "-IBu", name + ".py"], cwd=root, check=True)
