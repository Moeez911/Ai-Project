from app.utils.highlight import highlight


def test_matching_words_are_marked_by_their_stem():
    assert highlight("Running is fun. I run!", "run") == "<mark>Running</mark> is fun. I <mark>run</mark>!"


def test_html_in_the_page_is_made_harmless():
    marked = highlight('<script>alert("python")</script>', "python script")
    assert "<script>" not in marked
    assert "&lt;<mark>script</mark>&gt;" in marked


def test_phrases_and_or_are_understood():
    assert highlight("new york or java", '"new york" OR java') == "<mark>new</mark> <mark>york</mark> or <mark>java</mark>"


def test_nothing_to_mark():
    assert highlight("a & b", "zebra") == "a &amp; b"
    assert highlight(None, "zebra") == ""
