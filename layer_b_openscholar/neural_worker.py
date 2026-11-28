# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 215: Persistent on-demand local neural worker daemon for isolated Layer B (zero census imports).

Runs inside the isolated SSD ``venv-neural`` interpreter, listens on a user-private Unix domain
socket (0600 permissions), caches loaded ``SentenceTransformer`` embedders and Hugging Face
cross-encoder rerankers in RAM across calls, and auto-exits after ``idle_timeout`` seconds.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence


def default_worker_socket_path() -> Path:
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return Path(tempfile.gettempdir()) / f"layer_b_neural_worker_{uid}.sock"


def _handle_request(req: Dict[str, Any], embedders: Dict[str, Any], rerankers: Dict[str, Any]) -> Dict[str, Any]:
    op = str(req.get("op") or "").strip().lower()
    if op == "ping":
        return {
            "ok": True,
            "pid": os.getpid(),
            "loaded_embedders": sorted(embedders.keys()),
            "loaded_rerankers": sorted(rerankers.keys()),
        }
    if op == "shutdown":
        return {"ok": True, "shutting_down": True}
    if op == "embed":
        model_name = str(req["model"])
        texts = [str(t) for t in req.get("texts") or []]
        if not texts:
            return {"ok": True, "vectors": []}
        if model_name not in embedders:
            from sentence_transformers import SentenceTransformer

            embedders[model_name] = SentenceTransformer(model_name, device="cpu")
        vecs = embedders[model_name].encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return {"ok": True, "vectors": vecs.tolist()}
    if op == "rerank":
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        model_id = str(req["model"])
        query = str(req["query"])
        docs = [str(d)[:2500] for d in req.get("docs") or []]
        if not docs:
            return {"ok": True, "scores": []}
        if model_id not in rerankers:
            tok = AutoTokenizer.from_pretrained(model_id)
            mod = AutoModelForSequenceClassification.from_pretrained(model_id)
            mod.eval()
            rerankers[model_id] = (tok, mod)
        tok, mod = rerankers[model_id]
        pairs = [[query, d] for d in docs]
        enc = tok(pairs, padding=True, truncation=True, max_length=512, return_tensors="pt")
        with torch.no_grad():
            logits = mod(**enc).logits.view(-1).cpu().tolist()
        return {"ok": True, "scores": [float(x) for x in logits]}
    return {"ok": False, "error": f"unsupported op {op!r}"}


def run_worker_server(socket_path: str | Path | None = None, idle_timeout: float = 600.0) -> int:
    """Serve JSON-line requests over a local Unix domain socket until idle timeout or shutdown."""
    sock_path = Path(socket_path) if socket_path is not None else default_worker_socket_path()
    if sock_path.exists():
        try:
            sock_path.unlink()
        except OSError:
            pass
    sock_path.parent.mkdir(parents=True, exist_ok=True)

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    try:
        os.chmod(sock_path, 0o600)
    except OSError:
        pass
    srv.listen(8)
    srv.settimeout(float(idle_timeout))

    embedders: Dict[str, Any] = {}
    rerankers: Dict[str, Any] = {}
    try:
        while True:
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                break
            with conn:
                conn.settimeout(180.0)
                buf = b""
                while not buf.endswith(b"\n"):
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                if not buf:
                    continue
                try:
                    req = json.loads(buf.decode("utf-8"))
                    resp = _handle_request(req, embedders, rerankers)
                except Exception as exc:
                    resp = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                if resp.get("shutting_down"):
                    break
    finally:
        srv.close()
        try:
            sock_path.unlink()
        except OSError:
            pass
    return 0


class NeuralWorkerClient:
    """Client for the persistent Layer B ``venv-neural`` Unix-socket worker."""

    def __init__(
        self,
        venv_python: str | Path,
        hf_home: str | Path,
        socket_path: Optional[str | Path] = None,
        idle_timeout: float = 600.0,
        transport: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
    ) -> None:
        self.venv_python = Path(venv_python)
        self.hf_home = Path(hf_home)
        self.socket_path = Path(socket_path) if socket_path is not None else default_worker_socket_path()
        self.idle_timeout = float(idle_timeout)
        self._transport = transport

    def _raw_send(self, payload: Dict[str, Any], timeout: float = 180.0) -> Dict[str, Any]:
        if self._transport is not None:
            return self._transport(payload)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(self.socket_path))
            s.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            chunks: List[bytes] = []
            while True:
                data = s.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if data.endswith(b"\n"):
                    break
        return json.loads(b"".join(chunks).decode("utf-8"))

    def is_alive(self) -> bool:
        if self._transport is not None:
            return bool(self._transport({"op": "ping"}).get("ok"))
        if not self.socket_path.exists():
            return False
        try:
            return bool(self._raw_send({"op": "ping"}, timeout=2.0).get("ok"))
        except OSError:
            return False

    def ensure_started(self, startup_timeout: float = 15.0) -> None:
        if self.is_alive():
            return
        if self._transport is not None:
            return
        env = dict(os.environ, HF_HOME=str(self.hf_home))
        repo_root = str(Path(__file__).resolve().parents[1])
        env["PYTHONPATH"] = repo_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        subprocess.Popen(
            [
                str(self.venv_python),
                "-m",
                "layer_b_openscholar.neural_worker",
                "--socket",
                str(self.socket_path),
                "--idle-timeout",
                str(self.idle_timeout),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        deadline = time.monotonic() + float(startup_timeout)
        while time.monotonic() < deadline:
            if self.is_alive():
                return
            time.sleep(0.1)
        raise RuntimeError(f"Neural worker failed to start on {self.socket_path} within {startup_timeout}s")

    def request(self, payload: Dict[str, Any], timeout: float = 180.0) -> Dict[str, Any]:
        self.ensure_started()
        resp = self._raw_send(payload, timeout=timeout)
        if not resp.get("ok"):
            raise RuntimeError(f"Neural worker error: {resp.get('error')}")
        return resp

    def shutdown(self) -> Dict[str, Any]:
        if not self.is_alive():
            return {"ok": True, "already_stopped": True}
        return self._raw_send({"op": "shutdown"}, timeout=5.0)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Persistent Layer B neural worker daemon.")
    ap.add_argument("--socket", default=None)
    ap.add_argument("--idle-timeout", type=float, default=600.0)
    args = ap.parse_args()
    sys.exit(run_worker_server(socket_path=args.socket, idle_timeout=args.idle_timeout))
