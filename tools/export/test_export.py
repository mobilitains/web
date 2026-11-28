import pytest
from export import Exporter, front_matter, shortcode_arg


@pytest.fixture
def ex():
    e = Exporter(conn=None, allow_missing=True)
    e.item_path = {
        "velopolitain": "/velopolitain",
        "gare-du-chu": "/articles/gare-du-chu",
    }
    e.petitions = {"regionales-2021-x": "regionales-2021-X"}
    e.url_map = {
        "/tb/t/velopolitain/": "/velopolitain/",
        "/tb/p/cp/": "/communiques/cp/",
    }
    return e


def test_slug_link(ex):
    out = ex.convert("t", "voir [[slug:le vélo]]((Velopolitain))")
    assert out == "voir [le vélo](/velopolitain/)"


def test_dangling_slug_keeps_text(ex):
    assert ex.convert("t", "[[slug:x]]((nope))") == "x"
    assert any(
        "nope" in e
        for e in ex.report.entries["Dangling slugs (link removed, text kept)"]
    )


def test_cta_shortcode(ex):
    out = ex.convert("t", '[[action:Il dit "oui"]]((gare-du-chu))')
    assert out == '{{< cta href="/articles/gare-du-chu" label=`Il dit "oui"` >}}'


def test_don_and_contact_stripped(ex):
    assert ex.convert("t", "a [[don:]]((x)) b [[contact:c]]((d))") == "a  b"
    assert ex.report.entries["Donation markup stripped"]
    assert ex.report.entries["Contact buttons stripped"]


def test_absolute_site_link_rewritten(ex):
    out = ex.convert(
        "t", "[[externe:ici]]((https://www.mobilitains.fr/tb/t/velopolitain/))"
    )
    assert out == "[ici](/velopolitain/)"


def test_absolute_link_without_slash_and_with_query(ex):
    out = ex.convert("t", "[[externe:ici]]((https://www.mobilitains.fr/tb/p/cp?a=1))")
    assert out == "[ici](/communiques/cp/?a=1)"


def test_external_link_untouched(ex):
    out = ex.convert("t", "[[EXTERNE:site]]((https://example.org/a b))")
    assert out == '{{< button-externe href="https://example.org/a b" label="site" >}}'


def test_petition_link_lowercased(ex):
    out = ex.convert("t", "[[petition:X]]((regionales-2021-X))")
    assert out == "[X](/petitions/regionales-2021-x/)"


def test_heading_space_added(ex):
    assert (
        ex.convert("t", "##Titre\ntexte\n### Déjà bon")
        == "## Titre\ntexte\n### Déjà bon"
    )


def test_crlf_normalised(ex):
    assert ex.convert("t", "a\r\nb\r\n") == "a\nb"


def test_shortcode_arg_rejects_both_quotes():
    with pytest.raises(ValueError):
        shortcode_arg('a"b`c')


def test_front_matter_prunes_empty():
    fm = front_matter({"title": "T", "og": {"title": "", "image": None}, "x": ""})
    assert fm == "---\ntitle: T\n---\n"


def test_unmapped_site_link_keeps_exact_path(ex):
    out = ex.convert("t", "[[externe:q]]((https://www.mobilitains.fr/l/inconnu/3))")
    assert out == "[q](/l/inconnu/3)"


def test_shortcode_arg_uses_raw_string_when_needed():
    assert shortcode_arg("a\nb") == "`a\nb`"
    assert shortcode_arg("fin\\") == "`fin\\`"


def test_markdown_link_to_old_site_rewritten(ex):
    out = ex.convert(
        "t", "[v](https://www.mobilitains.fr/tb/t/velopolitain/?utm_source=x)"
    )
    assert out == "[v](/velopolitain/?utm_source=x)"


def test_redirects_list_both_slash_forms_and_splats_last(ex):
    lines = ex.redirects().splitlines()
    assert "/tb/t/velopolitain/ /velopolitain/ 301" in lines
    assert "/tb/t/velopolitain /velopolitain/ 301" in lines
    assert "/l/mentions-legales /mentions-legales/ 301" in lines
    rules = [line for line in lines if line and not line.startswith("#")]
    first_splat = next(i for i, line in enumerate(rules) if "*" in line)
    assert all("*" in line for line in rules[first_splat:])
    assert rules[-1] == "/tb/* / 301"


def test_redirects_refuse_conflicts(ex):
    ex.url_map["/l/mentions-legales/"] = "/ailleurs/"
    with pytest.raises(RuntimeError):
        ex.redirects()


def test_link_to_dropped_page_points_at_its_redirect(ex):
    out = ex.convert("t", "[AG](https://www.mobilitains.fr/tb/mlp/ag-2022/)")
    assert out == "[AG](/)"
    out = ex.convert("t", "[s](https://www.mobilitains.fr/ml/inscrire)")
    assert out == "[s](/lettres/inscription/)"


def test_links_to_dropped_articles(ex):
    ex.dropped_map = {"/tb/t/operation-pieton/": "/"}
    out = ex.convert(
        "t",
        "[[slug:vu]]((operation-pieton)) [[cta:Go]]((Operation-Pieton))"
        " [[externe:là]]((https://www.mobilitains.fr/tb/t/operation-pieton/))",
    )
    assert out == "vu  [là](/)"
    assert (
        len(
            ex.report.entries[
                "Links to dropped articles (link or CTA removed, text kept)"
            ]
        )
        == 2
    )
    assert ex.report.entries["Links to dropped old pages (pointed at their redirect)"]


def test_item_edits_need_their_anchor(ex):
    body = "# Notre mission\n\ntexte\n"
    assert ex.edit("t", "qui-sommes-nous", body).startswith("Les Mobilitains agissent")
    assert ex.edit("t", "autre", body) == body
    with pytest.raises(RuntimeError):
        ex.edit("t", "qui-sommes-nous", "rien\n")
