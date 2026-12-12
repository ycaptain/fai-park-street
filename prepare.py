"""Prepare an offline replay from the paper attachment."""

import argparse
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ARCHIVE_SHA256 = "270ec85be8676e6d4d75941ffc18f90898bcd1d8d2727371f1dcb35c16b750a0"
ORIGINAL_SHA256 = "3b224b9670cb4cca934f438ad6e471db78f78d8aec221af9808997751dd97c81"
PREVIOUS_SHA256 = "a779a3de952f9fe9f77f08f00e5b0a07bc082e5f8234e71f281a4685a6b5858b"


def prepare(archive, dest):
    data = archive.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest not in (ARCHIVE_SHA256, ORIGINAL_SHA256, PREVIOUS_SHA256):
        raise ValueError("Archive mismatch. Use code.zip from the original paper PDF.")
    if dest.exists():
        raise FileExistsError("Choose an unused output directory.")
    with ZipFile(BytesIO(data)) as bundle:
        files = {}
        for filename in bundle.namelist():
            f = Path(filename)
            if f.is_absolute() or ".." in f.parts or f.parts[0] != "study":
                raise ValueError("Unexpected path")
            files[f] = bundle.read(filename)
    dest.mkdir(parents=True, exist_ok=False)
    for path, data in files.items():
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"Verified archive. Run sh '{dest / 'study/run.sh'}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.archive, args.output)
