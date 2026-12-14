"""Crossref metadata is formatted for review without writing to the user's library."""

import httpx
import pytest

from researchflow.library import lookup

DOI = "10.5555/synthetic"


def query(client, monkeypatch, **metadata):
    def respond(url, **options):
        assert url == "https://api.crossref.org/works/10.5555%2Fsynthetic"
        assert options == {"timeout": 10}
        message = {"DOI": DOI, "title": ["Synthetic work"], **metadata}
        return httpx.Response(200, request=httpx.Request("GET", url), json={"message": message})

    monkeypatch.setattr(lookup.httpx, "get", respond)
    result = client.get("/api/bibliography/lookup", params={"identifier": DOI})
    assert result.status_code == 200, result.text
    return result.json()


def test_metadata_preview_keeps_paragraphs_and_leaves_saved_paper_untouched(client, monkeypatch):
    old = {"title": "Saved title", "doi": DOI, "abstract": "My own notes"}
    client.post("/api/papers", json=old).raise_for_status()
    before = client.get("/api/papers").json()
    record = query(
        client,
        monkeypatch,
        title=[
            "<jats:article-title>H<jats:sub>2</jats:sub>O &amp; CO<sub>2</sub></jats:article-title>"
        ],
        abstract="""
        <jats:abstract xmlns:jats="urn:synthetic">
          <jats:sec><jats:title>Results</jats:title>
            <jats:p>We <jats:italic>observed</jats:italic> &alpha; &lt; 0.1.</jats:p>
            <jats:p>Gain &#x2265; 10<sup>−3</sup> m<sup>2</sup>.</jats:p>
          </jats:sec>
        </jats:abstract>""",
        **{"container-title": ["<i>Energy</i> &amp; <bold>Earth</bold>"]},
    )
    assert record["title"] == "H₂O & CO₂"
    assert record["journal"] == "Energy & Earth"
    assert record["abstract"] == "Results\n\nWe observed α < 0.1.\n\nGain ≥ 10⁻³ m²."
    assert client.get("/api/papers").json() == before


def test_inline_math_is_readable_and_alternate_representations_are_not_repeated(
    client, monkeypatch
):
    abstract = r"""<jats:p>Set <jats:inline-formula><mml:math><mml:semantics>
        <mml:mrow>
          <mml:msup><mml:mi>x</mml:mi><mml:mn>2</mml:mn></mml:msup>
          <mml:mo>=</mml:mo>
          <mml:mfrac><mml:mi>y</mml:mi><mml:mn>2</mml:mn></mml:mfrac>
        </mml:mrow><mml:annotation encoding="application/x-tex">x^2=y/2</mml:annotation>
        </mml:semantics></mml:math></jats:inline-formula>.
        Then <jats:alternatives><jats:tex-math><![CDATA[\alpha < \beta]]></jats:tex-math>
        <mml:math><mml:mi>α</mml:mi><mml:mo>&lt;</mml:mo><mml:mi>β</mml:mi></mml:math>
        </jats:alternatives>.</jats:p>"""
    record = query(client, monkeypatch, abstract=abstract)
    assert record["abstract"] == r"Set x²=(y)/(2). Then \alpha < \beta."


@pytest.mark.parametrize(
    "abstract, expected",
    [
        ("<jats:p>A <jats:italic>word</jats:p><jats:p>说明<br/>续行", "A word\n\n说明\n续行"),
        ("&lt;jats:p&gt;A &amp; B&lt;/jats:p&gt;", "A & B"),
        ("<p>α<i>β</i>-γ<!-- note -->, k<sub>eff</sub></p>", "αβ-γ, k_{eff}"),
        ("<jats:p>a<b and c>d, p<0.05, x<y<z</jats:p>", "a<b and c>d, p<0.05, x<y<z"),
        ("A<B>C, x < y > z &amp; y &gt; 0", "A<B>C, x < y > z & y > 0"),
        ("A&nbsp;B &#60; C &unknown;", "A B < C &unknown;"),
        ("<jats:p>Truncated end.</jats:p", "Truncated end."),
        ("<jats:methods>A <bold>new</bold> result.</jats:methods>", "A new result."),
        ("A <i>word</i>.\n\nAnd <b> another </b> paragraph.", "A word.\n\nAnd another paragraph."),
        ("<p>Value 1.</p><p>Value 2.</p>", "Value 1.\n\nValue 2."),
        (
            "<jats:p>∂<mml:math><mml:msub><mml:mi>p</mml:mi>"
            "<mml:mn>1</mml:mn></mml:msub></mml:math></jats:p>",
            "∂p₁",
        ),
        (
            "<math><msup><mrow><mi>x</mi><mo>+</mo><mi>y</mi></mrow><mn>2</mn></msup></math>",
            "(x+y)²",
        ),
        (
            "<math><msqrt><msubsup><mi>p</mi><mn>1</mn><mn>2</mn></msubsup></msqrt></math>",
            "√(p₁²)",
        ),
        (None, ""),
    ],
)
def test_malformed_markup_and_literal_comparisons(client, monkeypatch, abstract, expected):
    assert query(client, monkeypatch, abstract=abstract)["abstract"] == expected


def test_plain_text_does_not_lose_scientific_notation_or_line_breaks(client, monkeypatch):
    title = "C++ std::vector<T> and std::vector<P> in R&D"
    abstract = "x<y && y>z.  A<B>C, p < 0.01.\n\nC₆H₁₂O₆ and &timeseries."
    record = query(client, monkeypatch, title=[title], abstract=abstract)
    assert record["title"] == title
    assert record["abstract"] == abstract
    assert record["journal"] == ""
