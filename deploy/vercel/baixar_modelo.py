"""Roda no build da Vercel (e no PC): baixa o modelo da busca e confere se o arquivo e exatamente o esperado."""

import hashlib
import sys
import urllib.request
from pathlib import Path

BASE = (
    "https://huggingface.co/Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q"
    "/resolve/faf4aa4225822f3bc6376869cb1164e8e3feedd0/"
)
FILES = {
    "model_optimized.onnx": "634d0f66c29dc934c8fa72b8a4fe91dd4d420a22f1d82a241058d4316e659a99",
    "tokenizer.json": "fa685fc160bbdbab64058d4fc91b60e62d207e8dc60b9af5c002c5ab946ded00",
}


def sha256(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        dest = folder / name
        if not dest.exists() or sha256(dest) != digest:
            print("Baixando", name, flush=True)
            urllib.request.urlretrieve(BASE + name, dest)
            if sha256(dest) != digest:
                dest.unlink()
                sys.exit(f"{name}: arquivo diferente do esperado.")
    print("Modelo pronto.")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "modelo"))
