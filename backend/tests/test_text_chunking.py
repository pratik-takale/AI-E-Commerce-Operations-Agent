from app.utils.text_chunking import chunk_text, clean_text


def test_clean_text_removes_nul_and_extra_whitespace():
    assert clean_text("Hello\x00   world\r\n\r\n\r\n\r\nNext") == "Hello world\n\nNext"


def test_clean_text_joins_hyphenated_words():
    assert clean_text("re-\nturn policy") == "return policy"


def test_empty_text_has_no_chunks():
    assert chunk_text("") == []


def test_short_text_is_one_chunk():
    assert chunk_text("Return Policy\n\nItems can be returned within 7 days.") == [
        "Return Policy Items can be returned within 7 days."
    ]


def test_long_text_is_split_with_overlap():
    text = " ".join(f"Sentence number {i} explains one rule." for i in range(40))
    chunks = chunk_text(text, max_chars=200, overlap_chars=60)
    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    # the last sentence of a chunk is repeated at the start of the next chunk
    assert chunks[0].split(". ")[-1] in chunks[1]


def test_very_long_word_is_hard_split():
    assert [len(c) for c in chunk_text("a" * 500, max_chars=200, overlap_chars=20)] == [200, 200, 100]