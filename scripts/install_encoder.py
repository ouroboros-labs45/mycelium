"""Explicit opt-in download of pinned MiniLM assets. No customer data is used."""
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

BASE = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
FILES = (
    ("tokenizer.json", "tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    ("onnx/model_qint8_arm64.onnx", "model.onnx", "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474"),
)


def main(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for remote, name, expected in FILES:
        path = directory / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            continue
        with urlopen(BASE + remote, timeout=90) as response:
            data = response.read(30_000_000)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected digest for {name}")
        temp = path.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(path)
    print(f"Verified MiniLM assets in {directory.resolve()}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
