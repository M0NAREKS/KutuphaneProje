from gate_controller.readers.mock_reader import MockReader
from gate_controller.services.tag_filter import TagFilter


def test_tag_filter_deduplicates_and_normalizes():
    tag_filter = TagFilter(batch_window_ms=500, absence_reset_seconds=2.0)
    tag_filter.add_tag(" e2000001 ", now=0.0)
    tag_filter.add_tag("E2000001", now=0.1)
    tag_filter.add_tag("e2000002", now=0.2)

    assert tag_filter.flush_ready_batch(now=0.3) == []
    assert tag_filter.flush_ready_batch(now=0.5) == ["E2000001", "E2000002"]


def test_tag_filter_cooldown_blocks_recent_tag():
    tag_filter = TagFilter(batch_window_ms=500, absence_reset_seconds=2.0)
    tag_filter.add_tag("E2000001", now=0.0)
    assert tag_filter.flush_ready_batch(now=0.5) == ["E2000001"]

    tag_filter.add_tag("E2000001", now=1.0)
    tag_filter.add_tag("E2000002", now=1.0)
    assert tag_filter.flush_ready_batch(now=1.5) == ["E2000002"]


def test_mock_reader_returns_none_on_eof(monkeypatch):
    def raise_eof(_prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    reader = MockReader()
    assert reader.read_tags() is None


def test_mock_reader_filters_non_hex_input(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "xyz, E2000001, 123G")
    reader = MockReader()
    assert reader.read_tags() == ["E2000001"]