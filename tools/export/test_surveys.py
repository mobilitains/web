import yaml
from surveys import dump, plain, prune, slugify, unindent, unique_id


def test_slugify_strips_accents_and_punctuation():
    assert slugify("(44) Loire-Atlantique") == "44-loire-atlantique"
    assert slugify("Rezé à gauche toute !") == "reze-a-gauche-toute"


def test_unique_id_suffixes_collisions():
    taken: set[str] = set()
    assert [unique_id("x", taken) for _ in range(3)] == ["x", "x-2", "x-3"]


def test_plain_normalises_newlines_and_trailing_blanks():
    assert plain("a  \r\nb\t\r\n\r\n") == "a\nb"


def test_dump_uses_block_style_and_round_trips():
    data = {"answers": {"q1": "ligne 1\nligne 2"}, "title": "Été"}
    text = dump(data)
    assert "q1: |" in text
    assert yaml.safe_load(text) == data


def test_prune_keeps_lists_but_drops_empty_values():
    assert prune({"a": "", "b": [{"c": None, "d": 1}], "e": {}}) == {"b": [{"d": 1}]}


def test_unindent_keeps_sub_questions_out_of_code_blocks():
    text = "Intro.\n\n    a. Premier point.\n    \n\tb. Second point."
    assert unindent(text) == "Intro.\n\na. Premier point.\n\nb. Second point."
    assert unindent(None) == ""
