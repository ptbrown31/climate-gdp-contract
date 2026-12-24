"""Get only the two upstream replication inputs needed for this specification."""

from pathlib import Path
import hashlib, urllib.request

HERE = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/dkaenzig/micc_replication/2425cebfa85772441d3f0672b9bdb301c42131a2/1_empirics/"
files = {
    "data/micc_pwt_ts.dta": "5b6d108ca7d4c0245ebe01c5d10abaefda13387505f190431c11ba3b6e40dd8c",
    "output/gshock_tsS.csv": "a819d75601520c65a1fc4fab23afcb2bc979f56cef3fb7f0fa160afa1038c8cd",
}


def prepare():
    for name, sha in files.items():
        f = HERE / "proof/upstream/1_empirics" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        data = (
            f.read_bytes()
            if f.exists()
            else urllib.request.urlopen(BASE + name, timeout=60).read()
        )
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"Unexpected version of {name}")
        if not f.exists():
            f.write_bytes(data)
        print("Verified", name)


if __name__ == "__main__":
    prepare()
