"""Stale content, schema drift and missing metadata must be detected before serving."""
from react_docs_rag.index.freshness import check_freshness, check_structure, check_sync, fingerprint
from react_docs_rag.index.validate import validate_record

KNOWN = {"synchronizing-with-effects"}


def chunk(**overrides):
    record = {"chunk_id": "synchronizing-with-effects::structure::007", "source": "synchronizing-with-effects",
              "title": "Synchronizing with Effects", "section": "Step 3: Add cleanup if needed",
              "content_type": "prose", "strategy": "structure", "chunk_index": 7, "start_char": 9120,
              "n_tokens": 150, "text": "Return a cleanup function from your Effect."}
    record.update(overrides)
    return record


def test_stale_content_detected_after_source_edit(tmp_path):
    page = tmp_path / "synchronizing-with-effects.md"
    page.write_text("Return a cleanup function.")
    saved = fingerprint(tmp_path)
    page.write_text("Cleanup functions are optional now.")  # docs changed, index not rebuilt
    assert check_freshness(saved, fingerprint(tmp_path))["stale"] == ["synchronizing-with-effects"]


def test_added_and_removed_pages_detected(tmp_path):
    (tmp_path / "old-page.md").write_text("old")
    saved = fingerprint(tmp_path)
    (tmp_path / "old-page.md").unlink()
    (tmp_path / "new-page.md").write_text("new")
    result = check_freshness(saved, fingerprint(tmp_path))
    assert result["added"] == ["new-page"] and result["removed"] == ["old-page"]


def test_unchanged_corpus_is_fresh(tmp_path):
    (tmp_path / "page.md").write_text("same")
    saved = fingerprint(tmp_path)
    assert check_freshness(saved, fingerprint(tmp_path)) == {"stale": [], "added": [], "removed": []}


def test_schema_drift_renamed_field_is_rejected():
    record = chunk()
    record["doc"] = record.pop("source")  # upstream renamed "source" to "doc"
    codes = {i.code for i in validate_record(record, KNOWN) if i.severity == "reject"}
    assert "missing_field" in codes


def test_missing_section_metadata_is_rejected():
    codes = {i.code for i in validate_record(chunk(section=""), KNOWN) if i.severity == "reject"}
    assert "missing_field" in codes


def test_structure_drift_page_lost_its_headings():
    flat = [chunk(source="page-without-headings", section="(intro)", chunk_index=i) for i in range(6)]
    healthy = [chunk(section=s) for s in ["(intro)", "Step 1", "Step 2", "Step 3"]]
    assert check_structure(flat + healthy) == ["page-without-headings"]


def test_index_out_of_sync_is_detected():
    assert not check_sync(n_vectors=2889, n_records=2890)
