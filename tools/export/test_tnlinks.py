from tnlinks import transform


def tag(cls: str, label: str, arg: str) -> str:
    return f"<{cls}|{label}|{arg}>"


def test_plain_text_unchanged():
    text = "Rien à voir : (ni [ici]) ni là."
    assert transform(text, tag) == text


def test_basic_match():
    assert transform("a [[slug:Le vélo]]((velopolitain)) b", tag) == (
        "a <slug|Le vélo|velopolitain> b"
    )


def test_empty_label():
    assert transform("[[don:]]((Soutenir))", tag) == "<don||Soutenir>"


def test_colon_allowed_in_arg():
    assert transform("[[externe:site]]((https://x.fr/a))", tag) == (
        "<externe|site|https://x.fr/a>"
    )


def test_markdown_link_untouched():
    text = "voir [le site](https://example.org) et [x]"
    assert transform(text, tag) == text


def test_aborted_match_copied_through():
    # A colon in the label aborts the match, as in the old parser.
    text = "[[externe:a:b]]((u))"
    assert transform(text, tag) == text


def test_unterminated_at_end_flushed():
    assert transform("fin [[slug:x]]((abc", tag) == "fin [[slug:x]]((abc"
    assert transform("fin [[slug:x]]((abc)", tag) == "fin [[slug:x]]((abc)"


def test_two_matches():
    text = "[[a:1]]((x)) et [[b:2]]((y))"
    assert transform(text, tag) == "<a|1|x> et <b|2|y>"
