#!/usr/bin/env python3
"""Optional, reproducible *measurement* endpoint for the dense path.

This is NOT Qwen3-Embedding and not a retrieval model recommendation. It is a
local TF-IDF + TruncatedSVD (LSA) embedding server that lets anyone measure
`--backend auto` and `--backend semantic` on a corpus when no embedding server
(Qwen3 on Ollama/TEI/MTPLX) is available. It makes the numbers in README
reproducible without a GPU, a model download or a cloud account.

Dev tool only: NOT imported by the package, NOT installed by install.py, NOT
needed at runtime. Requires `pip install scikit-learn` (numpy/scipy come with
it); the mee-know core stays standard-library only.

Usage:

    pip install scikit-learn
    python3 scripts/embedding-lsa.py --dir /path/to/notes --port 8123
    MEE_KNOW_EMBED_URL=http://127.0.0.1:8123/v1/embeddings \\
    MEE_KNOW_EMBED_QUERY_INSTRUCTION='' \\
    MEE_KNOW_EMBED_TIMEOUT_S=10 \\
    python3 scripts/eval.py corpus/questions.tsv --backend auto --backend semantic

The Qwen3 `Instruct:`/`Query:` prefix must be disabled for this model (set the
variable to an empty string): LSA has no instruction tuning. Vectors are
L2-normalised 256-dim (default), deterministic for a fixed corpus, and the
server only listens on localhost. It reads the notes once at startup and never
writes anywhere.
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import Normalizer
except ImportError:
    print("embedding-lsa: install the optional dev dependency: pip install scikit-learn",
          file=sys.stderr)
    raise SystemExit(1) from None


def notes(dirpath: Path) -> list[str]:
    """One training passage per substantial line, so SVD has enough documents."""
    paths = sorted(p for p in dirpath.rglob("*.md") if not p.name.startswith("."))
    if not paths:
        raise SystemExit("embedding-lsa: no .md notes under {}".format(dirpath))
    passages = [
        line.strip() for path in paths
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if len(line.strip()) > 20
    ]
    return passages or [p.read_text(encoding="utf-8", errors="replace") for p in paths]


def fit(texts: list[str], dim: int):
    """TF-IDF (word + character n-grams), SVD, L2 normalisation."""
    vectorizer = TfidfVectorizer(
        lowercase=True, strip_accents="unicode", sublinear_tf=True,
        ngram_range=(1, 2), min_df=1, max_features=50000,
    )
    matrix = vectorizer.fit_transform(texts)
    components = min(dim, max(8, min(matrix.shape) - 1))
    model = make_pipeline(vectorizer, TruncatedSVD(n_components=components,
                                                   random_state=0),
                          Normalizer(copy=False))
    model.fit(texts)
    return model, components


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    model = None

    def do_POST(self) -> None:  # noqa: N802 - http.server's name
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            texts = [str(item) for item in (payload.get("input") or [])]
            matrix = self.model.transform(texts)
            data = [{"object": "embedding", "index": number,
                     "embedding": [float(value) for value in matrix[number]]}
                    for number in range(len(texts))]
            body = json.dumps({"object": "list", "data": data,
                               "model": "local-lsa", "usage": {}}).encode("utf-8")
            code = 200
        except Exception as exc:  # noqa: BLE001 - a stub must not kill a measurement
            body = json.dumps({"error": str(exc)}).encode("utf-8")
            code = 400
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, help="folder of .md notes to fit on")
    parser.add_argument("--port", type=int, default=8123)
    parser.add_argument("--dim", type=int, default=256)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)
    texts = notes(Path(args.dir).expanduser())
    Handler.model, dimensions = fit(texts, args.dim)
    print("embedding-lsa: {} passages, {} dims, http://{}:{}/v1/embeddings".format(
        len(texts), dimensions, args.host, args.port), flush=True)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
