"""Self-check cho retry enrichment: 503 phải đổi key, không gọi lại key vừa lỗi."""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import src.metadata.metadata_enricher as me


class _FailClient:
    """Luôn trả 503, ghi lại key index đã bị gọi."""

    def __init__(self, idx, calls):
        self.idx = idx
        self.calls = calls
        self.models = self

    def generate_content(self, **kwargs):
        self.calls.append(self.idx)
        raise RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")


def _make(n=3):
    enricher = object.__new__(me.MetadataEnricher)  # bỏ __init__ để khỏi đọc .env
    calls = []
    enricher.gemini_clients = [_FailClient(i, calls) for i in range(n)]
    enricher.gemini_invalid_keys = set()
    enricher.gemini_affinity = {}
    enricher.gemini_affinity_lock = threading.Lock()
    enricher.gemini_key_buckets = [me.TokenBucket(rpm=30) for _ in range(n)]
    enricher.enrich_model = "fake-model"
    enricher.enrich_config = None
    return enricher, calls


def test_503_rotates_keys_then_falls_back(monkeypatch):
    monkeypatch.setattr(me.time, "sleep", lambda s: None)

    enricher, calls = _make(3)
    out = enricher._llm_complete_gemini("prompt", "chunk-1")

    assert out == ""
    assert len(set(calls)) == 3, f"phải thử 3 key khác nhau, thực tế: {calls}"
    assert len(calls) == 3, f"phải dừng sau 3 lần, thực tế: {calls}"


class _OkClient:
    def __init__(self, reply):
        self.reply = reply
        self.models = self

    def generate_content(self, **kwargs):
        import types as _t
        return _t.SimpleNamespace(text=self.reply, usage_metadata=None)


def _chunk():
    return me.ProcessedChunk(document_name="a.pdf", breadcrumb="a.pdf", content="Quy định nghỉ phép năm")


def test_fallback_khong_duoc_danh_dau_la_llm(monkeypatch):
    monkeypatch.setattr(me.time, "sleep", lambda s: None)
    enricher, _ = _make(3)

    out = enricher.enrich_chunk(_chunk())

    assert out.enriched_by_llm is False
    assert out.summary  # fallback vẫn phải có nội dung


def test_llm_thanh_cong_thi_danh_dau_la_llm(monkeypatch):
    monkeypatch.setattr(me.time, "sleep", lambda s: None)
    enricher, _ = _make(3)
    enricher.gemini_clients = [_OkClient('{"summary":"tóm tắt","keywords":["phép"],"hypothetical_questions":["nghỉ phép bao nhiêu ngày?"]}')]

    out = enricher.enrich_chunk(_chunk())

    assert out.enriched_by_llm is True
    assert out.hypothetical_questions == ["nghỉ phép bao nhiêu ngày?"]

