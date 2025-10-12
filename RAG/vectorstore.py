from __future__ import annotations

from typing import List, Dict, Any, Tuple
import os
import json
import numpy as np
import faiss


class VectorStore:
    def __init__(self, data_dir: str, name: str, dim: int):
        self.data_dir = os.path.abspath(data_dir)
        self.name = name
        self.dim = dim
        os.makedirs(self.data_dir, exist_ok=True)

        self.index_path = os.path.join(self.data_dir, f"{self.name}.faiss")
        self.meta_path = os.path.join(self.data_dir, f"{self.name}.metas.jsonl")
        self.cfg_path = os.path.join(self.data_dir, f"{self.name}.config.json")

        self.index: faiss.Index = None
        self.metas: List[Dict[str, Any]] = []
        self._metric = "cosine"

        self._load()

    @staticmethod
    def _normalize(vecs: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
        return vecs / norms

    def _create_index(self) -> faiss.Index:
        # Cosine similarity via inner product on normalized vectors
        return faiss.IndexFlatIP(self.dim)

    def _load(self):
        if os.path.exists(self.meta_path):
            with open(self.meta_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        self.metas.append(json.loads(line))

        if os.path.exists(self.cfg_path):
            cfg = json.loads(open(self.cfg_path, "r", encoding="utf-8").read())
            self.dim = int(cfg.get("dim", self.dim))
            self._metric = cfg.get("metric", self._metric)

        if os.path.exists(self.index_path):
            with open(self.index_path, "rb") as fh:
                data = fh.read()
            arr = np.frombuffer(data, dtype=np.uint8)
            self.index = faiss.deserialize_index(arr)
            if self.index.d != self.dim:
                raise ValueError(
                    f"Index dimension mismatch: {self.index.d} vs expected {self.dim}"
                )
        else:
            self.index = self._create_index()

        if self.index.ntotal != len(self.metas):
            if len(self.metas) == 0:
                # Fresh index, nothing to reconcile
                self.index = self._create_index()
            else:
                raise ValueError(
                    "Index and metadata count mismatch. Re-ingest the dataset to rebuild."
                )

    def _persist(self):
        tmp_index = self.index_path + ".tmp"
        serialized = faiss.serialize_index(self.index).tobytes()
        with open(tmp_index, "wb") as fh:
            fh.write(serialized)
        os.replace(tmp_index, self.index_path)

        tmp_meta = self.meta_path + ".tmp"
        with open(tmp_meta, "w", encoding="utf-8") as fh:
            for meta in self.metas:
                fh.write(json.dumps(meta, ensure_ascii=False) + "\n")
        os.replace(tmp_meta, self.meta_path)

        tmp_cfg = self.cfg_path + ".tmp"
        with open(tmp_cfg, "w", encoding="utf-8") as fh:
            json.dump({"dim": self.dim, "metric": self._metric}, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_cfg, self.cfg_path)

    def add(self, embeddings: np.ndarray, metas: List[Dict[str, Any]]) -> int:
        assert embeddings.shape[1] == self.dim, "embedding dimension mismatch"
        vecs = embeddings.astype("float32")
        vecs = self._normalize(vecs)
        self.index.add(vecs)
        self.metas.extend(metas)
        self._persist()
        return len(metas)

    def search(self, query_vec: np.ndarray, top_k: int = 5) -> List[Tuple[int, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []
        q = query_vec.reshape(1, -1).astype("float32")
        q = self._normalize(q)
        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(q, k)
        return [
            (int(idx), float(score))
            for idx, score in zip(indices[0], scores[0])
            if idx >= 0
        ]

    def get(self, idx: int) -> Dict[str, Any]:
        return self.metas[idx]

    def stats(self) -> Dict[str, Any]:
        return {
            "count": int(self.index.ntotal if self.index else 0),
            "dim": int(self.dim),
            "name": self.name,
            "path": self.data_dir,
            "metric": self._metric,
        }
