"""Check the regenerated arrays, response estimates and all figure data."""

from pathlib import Path
import numpy as np
import json, base64

root = Path(__file__).resolve().parent


def read(path):
    js = path.read_text().strip()
    assert js.startswith("window.figureInputs=") and js.endswith(";")
    return json.loads(js.split("=", 1)[1][:-1])


saved = read(root / "web/climate-gdp-draws.js")
rebuilt = read(root / "results/climate-gdp-draws.js")


def close(x, y, label):
    np.testing.assert_allclose(x, y, rtol=1e-7, atol=1.1e-6, err_msg=label)


def compare(a, b, path=""):
    if isinstance(a, dict):
        assert set(a) == set(b), (path, set(a) ^ set(b))
        for key in a:
            compare(a[key], b[key], path + "/" + key)
    elif isinstance(a, list):
        assert len(a) == len(b), path
        if a and isinstance(a[0], (float, int)):
            close(a, b, path)
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                compare(x, y, path + "/" + str(i))
    elif path.endswith(("/draws", "/weather")):

        def decode(s):
            return np.frombuffer(base64.b64decode(s), dtype="<f4" if path.endswith("/draws") else "<f8")

        close(decode(a), decode(b), path)
    elif isinstance(a, (int, float)):
        close(a, b, path)
    else:
        assert a == b, (path, a, b)


compare(saved, rebuilt)
print(
    "All figure inputs agree with the web version within numerical tolerance."
)
