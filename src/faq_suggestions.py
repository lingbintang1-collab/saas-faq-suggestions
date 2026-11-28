from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class VectorGateway(Protocol):
    def embed(self, text: str) -> list[float]: ...
    def query(self, collection: str, embedding: list[float], tenant_id: str, stage: str) -> list[dict[str, Any]]: ...


@dataclass(frozen=True)
class SuggestionRequest:
    tenant_id: str
    stage: str
    text: str


@dataclass(frozen=True)
class FaqEntry:
    faq_id: str
    tenant_id: str
    stage: str
    title: str
    answer: str


FAQ_ENTRIES = (
    FaqEntry("faq-admin-deactivate", "acme", "admin", "Deactivate a team member", "Admins can deactivate a user from Members."),
    FaqEntry("faq-admin-roles", "acme", "admin", "Change an administrator's role", "Owners can update roles from Members."),
    FaqEntry("faq-onboarding-invite", "acme", "onboarding", "Invite your first teammates", "Open Members and choose Invite."),
)


class InfraiGateway:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, body: dict[str, Any] | None, request_id: str | None = None) -> dict[str, Any]:
        payload = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"{self.base_url}{path}", data=payload, method=method)
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        if request_id:
            request.add_header("Idempotency-Key", request_id)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = str(detail.get("code", "REQUEST_REJECTED")) if isinstance(detail, dict) else "REQUEST_REJECTED"
                if status == 429 and attempt < 3:
                    delay = float(error.headers.get("Retry-After", 2**attempt)) if 'error' in locals() else float(2**attempt)
                    time.sleep(delay)
                    continue
                raise InfraiError(code, detail, status)
            return envelope
        raise InfraiError("REQUEST_REJECTED", {"message": "retry limit reached"}, status)

    def embed(self, text: str) -> list[float]:
        # OpenAI-compatible base_url="https://api.infrai.cc/v1"
        envelope = self._request("POST", "/v1/embeddings", {"input": text, "model": "text-embedding-3-small"})
        return list(envelope["data"]["data"][0]["embedding"])

    def create_collection(self, collection: str, dimension: int) -> None:
        self._request("POST", "/v1/vector/collection/create", {"collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {"purpose": "tenant-faq"}}, collection)

    def upsert(self, collection: str, vectors: list[dict[str, Any]]) -> None:
        self._request("POST", "/v1/vector/upsert", {"collection": collection, "vectors": vectors}, f"seed-{collection}")

    def query(self, collection: str, embedding: list[float], tenant_id: str, stage: str) -> list[dict[str, Any]]:
        envelope = self._request("POST", "/v1/vector/query", {"collection": collection, "embedding": embedding, "top_k": 5, "filter": {"tenant_id": tenant_id, "stage": stage}, "include_metadata": True})
        return list(envelope["data"].get("matches", envelope["data"]))


class FaqSuggestionService:
    def __init__(self, gateway: VectorGateway, collection: str = "saas-faq"):
        self.gateway = gateway
        self.collection = collection

    def suggest(self, request: SuggestionRequest) -> list[dict[str, Any]]:
        if not request.text.strip():
            return []
        matches = self.gateway.query(self.collection, self.gateway.embed(request.text), request.tenant_id, request.stage)
        return sorted(matches, key=lambda match: float(match.get("score", 0)), reverse=True)[:3]


def seed_vectors(gateway: InfraiGateway, collection: str = "saas-faq") -> None:
    dimension = len(gateway.embed(FAQ_ENTRIES[0].title))
    gateway.create_collection(collection, dimension)
    vectors = [{"id": entry.faq_id, "values": gateway.embed(entry.title), "metadata": {"tenant_id": entry.tenant_id, "stage": entry.stage, "title": entry.title, "answer": entry.answer}} for entry in FAQ_ENTRIES]
    gateway.upsert(collection, vectors)
