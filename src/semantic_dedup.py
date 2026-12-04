from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class GameRecord:
    record_id: str
    record_type: str
    title: str
    body: str

    def text(self) -> str:
        return f"{self.record_type}: {self.title}\n{self.body}".strip()


@dataclass(frozen=True)
class ReviewDecision:
    record_id: str
    state: str
    nearest_record_id: str | None
    score: float
    action: str


class EmbeddingStore(Protocol):
    def embedding(self, text: str) -> list[float]: ...

    def query(self, vector: list[float], top_k: int) -> list[dict[str, Any]]: ...

    def upsert(self, record: GameRecord, vector: list[float]) -> None: ...


class InfraiError(RuntimeError):
    def __init__(self, detail: Any, status: int):
        super().__init__(str(detail))
        self.detail = detail
        self.status = status


class InfraiGateway:
    def __init__(self, collection: str = "game-record-review", dimension: int = 1536):
        self.base_url = "https://api.infrai.cc"
        self.key = os.environ.get("INFRAI_API_KEY", "")
        self.collection = collection
        self.dimension = dimension
        self._collection_ready = False

    def _request(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    status, raw, headers = response.status, response.read(), response.headers
            except urllib.error.HTTPError as exc:
                status, raw, headers = exc.code, exc.read(), exc.headers
            except urllib.error.URLError as exc:
                raise InfraiError(str(exc.reason), 503) from exc
            envelope = json.loads(raw.decode("utf-8") or "{}")
            if not envelope.get("ok"):
                if status == 429 and attempt < 3:
                    delay = float(headers.get("Retry-After", 2 ** attempt))
                    time.sleep(delay)
                    continue
                raise InfraiError(envelope.get("error", "request rejected"), status)
            return envelope
        raise InfraiError("retry budget exhausted", 429)

    def embedding(self, text: str) -> list[float]:
        envelope = self._request("POST", "/v1/embeddings", {"input": text, "model": "text-embedding-3-small"})
        return envelope["data"]["data"][0]["embedding"]

    def _ensure_collection(self) -> None:
        if not self._collection_ready:
            self._request("POST", "/v1/vector/collection/create", {"collection": self.collection, "dimension": self.dimension, "metric": "cosine", "metadata": {}})
            self._collection_ready = True

    def query(self, vector: list[float], top_k: int) -> list[dict[str, Any]]:
        self._ensure_collection()
        envelope = self._request("POST", "/v1/vector/query", {"collection": self.collection, "embedding": vector, "top_k": top_k, "filter": {}, "include_metadata": True})
        return envelope.get("data", {}).get("matches", [])

    def upsert(self, record: GameRecord, vector: list[float]) -> None:
        self._ensure_collection()
        self._request("POST", "/v1/vector/upsert", {"collection": self.collection, "vectors": [{"id": record.record_id, "values": vector, "metadata": {"record_type": record.record_type, "title": record.title}}]})


class SemanticDeduplicator:
    def __init__(self, store: EmbeddingStore, threshold: float = 0.86):
        self.store = store
        self.threshold = threshold

    def review(self, record: GameRecord) -> ReviewDecision:
        vector = self.store.embedding(record.text())
        matches = self.store.query(vector, top_k=1)
        nearest = matches[0] if matches else None
        score = float(nearest.get("score", 0.0)) if nearest else 0.0
        duplicate = nearest is not None and score >= self.threshold
        decision = ReviewDecision(record.record_id, "duplicate" if duplicate else "new", nearest.get("id") if nearest else None, score, "hold_for_review" if duplicate else "publish")
        self.store.upsert(record, vector)
        return decision
