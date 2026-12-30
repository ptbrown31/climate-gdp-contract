"""Get the nine files from the replication package of Bilal and Känzig (2026) that the pipeline reads."""

from pathlib import Path
import hashlib, urllib.request

HERE = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/dkaenzig/micc_replication/2425cebfa85772441d3f0672b9bdb301c42131a2/"
files = {
    "1_empirics/data/micc_pwt_ts.dta": "5b6d108ca7d4c0245ebe01c5d10abaefda13387505f190431c11ba3b6e40dd8c",
    "1_empirics/output/gshock_tsS.csv": "a819d75601520c65a1fc4fab23afcb2bc979f56cef3fb7f0fa160afa1038c8cd",
    "1_empirics/output/gshock_plS.csv": "8e73b3cc1984ea1526c49059809375f4da0655c8f32f5ed49e8be1d85235ad5b",
    "1_empirics/output/gshock_tsL.csv": "43b2bad47840212efa63ff88f96868e01e3fb0134aff4cdb535c94506ba21489",
    "1_empirics/output/gshock_plL.csv": "919860a536610cba29b13754fce058e5281eeb528458bf9b8e1e9424e5e82806",
    "1_empirics/output/bootci_gshock_trans_tsS.csv": "5b48c30c9f26505588af99fe61fcfbe0787caafd2ef0e289b510f30cb26b19dd",
    "1_empirics/output/bootci_gshock_tsS_su.csv": "b5190df11615894d4bb1c7bced347f0c82ed579a7f05f5f5188923a854707d7a",
    "2_model/tables/011326/DamageParamers011326.csv": "71fc4a114e185beeeed380030c54e487f8fd916b9917b3a7987ee829b72563d5",
    "2_model/tables/011326/OutputPath011326.csv": "459f44cd154a974921beb6f8384bde8c9fb3ac75b5dcbf2a28b746d01a273e32",
}


def prepare():
    for name, sha in files.items():
        f = HERE / "proof/upstream" / name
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
