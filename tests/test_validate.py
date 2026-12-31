"""Malformed chunk records must be rejected or flagged before embedding."""
from react_docs_rag.index.validate import validate_batch, validate_record

KNOWN = {"synchronizing-with-effects"}


def valid_record(**overrides):
    record = {
        "chunk_id": "synchronizing-with-effects::structure::007",
        "source": "synchronizing-with-effects",
        "title": "Synchronizing with Effects",
        "section": "Step 3: Add cleanup if needed",
        "content_type": "prose",
        "strategy": "structure",
        "chunk_index": 7,
        "start_char": 9120,
        "n_tokens": 150,
        "text": "Some Effects need to specify how to stop, undo, or clean up...",
    }
    record.update(overrides)
    return record


def codes(issues, severity=None):
    return {i.code for i in issues if severity is None or i.severity == severity}


def test_valid_record_passes():
    assert validate_record(valid_record(), KNOWN) == []


def test_rejects_missing_source():
    record = valid_record()
    del record["source"]
    assert "missing_field" in codes(validate_record(record, KNOWN), "reject")


def test_rejects_unknown_source():
    issues = validate_record(valid_record(source="deleted-page"), KNOWN)
    assert "unknown_source" in codes(issues, "reject")


def test_rejects_empty_section():
    issues = validate_record(valid_record(section="   "), KNOWN)
    assert "missing_field" in codes(issues, "reject")


def test_rejects_empty_text():
    issues = validate_record(valid_record(text=""), KNOWN)
    assert "missing_field" in codes(issues, "reject")


def test_rejects_invalid_content_type():
    issues = validate_record(valid_record(content_type="markdown"), KNOWN)
    assert "bad_content_type" in codes(issues, "reject")


def test_rejects_offset_not_found():
    issues = validate_record(valid_record(start_char=-1), KNOWN)
    assert "bad_offset" in codes(issues, "reject")


def test_rejects_chunk_over_model_limit():
    issues = validate_record(valid_record(n_tokens=305), KNOWN)
    assert "over_model_limit" in codes(issues, "reject")


def test_flags_heading_only_chunk_without_rejecting():
    issues = validate_record(valid_record(n_tokens=4, text="## Step 1"), KNOWN)
    assert codes(issues, "flag") == {"too_small"}
    assert codes(issues, "reject") == set()


def test_rejects_duplicate_chunk_ids_in_batch():
    results = validate_batch([valid_record(), valid_record()], KNOWN)
    assert all("duplicate_id" in codes(issues, "reject") for _, issues in results)
