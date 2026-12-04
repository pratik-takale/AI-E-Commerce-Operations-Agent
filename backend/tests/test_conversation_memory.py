from app.utils.conversation_memory import build_window, estimate_tokens, make_title


def messages(count: int) -> list[dict]:
    return [{"role": "user", "content": f"message {i}"} for i in range(count)]


def test_token_estimate():
    assert estimate_tokens("") == 1
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2


def test_message_count_limit_keeps_the_newest():
    window = build_window(messages(30), max_messages=10, max_tokens=1000, max_message_chars=600)
    assert len(window) == 10
    assert window[0]["content"] == "message 20"
    assert window[-1]["content"] == "message 29"


def test_token_limit_drops_the_oldest_first():
    window = build_window(messages(30), max_messages=10, max_tokens=20, max_message_chars=600)
    assert [m["content"] for m in window] == ["message 28", "message 29"]


def test_long_message_is_truncated():
    window = build_window([{"role": "user", "content": "a" * 2000}], 10, 1000, 100)
    assert len(window[0]["content"]) == 100
    assert window[0]["content"].endswith("...")


def test_newest_message_is_always_kept():
    window = build_window([{"role": "user", "content": "x" * 5000}], 10, 5, 600)
    assert len(window) == 1


def test_empty_history():
    assert build_window([], 10, 1000, 600) == []


def test_title():
    assert make_title("  Show   me\nlaptops ") == "Show me laptops"
    assert make_title("") == "New chat"
    long_title = make_title("word " * 50)
    assert len(long_title) <= 60 and long_title.endswith("...")