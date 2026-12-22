from app.services.text_processing import tokenize, tokenize_with_positions


def test_tokenize_lowercases_and_removes_punctuation_and_stop_words():
    assert tokenize("The Cat, and the DOG!") == ["cat", "dog"]


def test_tokenize_stems_words_to_the_same_token():
    assert tokenize("running") == tokenize("runs") == ["run"]


def test_positions_count_the_dropped_stop_words():
    assert tokenize_with_positions("Python is fun. Learn Python.") == [
        ("python", 0), ("fun", 2), ("learn", 3), ("python", 4),
    ]
