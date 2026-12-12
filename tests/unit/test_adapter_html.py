"""Unit tests for tools/src/adapter_html.py"""

import pandas as pd

from tools.src.adapter_html import render_page, render_table


class TestRenderPage:
    def test_full_document_structure(self):
        html = render_page(title="My title", body="<p>body</p>")
        assert html.startswith("<!doctype html>")
        assert '<html lang="en">' in html
        assert '<meta charset="utf-8">' in html
        assert "<title>My title · West District XC League</title>" in html
        assert "<h1>My title</h1>" in html
        assert "<p>body</p>" in html
        assert "</html>" in html

    def test_title_is_escaped(self):
        html = render_page(title="<b>bold</b>", body="")
        assert "<b>bold</b>" not in html
        assert "&lt;b&gt;bold&lt;/b&gt;" in html

    def test_no_external_assets_or_scripts(self):
        html = render_page(title="t", body="<p>x</p>")
        assert "<script" not in html
        assert "<link" not in html
        assert "@import" not in html

    def test_back_link_present_by_default_and_escaped(self):
        html = render_page(title="t", body="", back_href='a"b.html')
        assert 'href="a&quot;b.html"' in html

    def test_back_link_can_be_omitted(self):
        html = render_page(title="t", body="", back_href=None)
        assert 'class="back"' not in html

    def test_lede_is_rendered_and_escaped(self):
        html = render_page(title="t", body="", lede="What <b>this</b> is")
        assert '<p class="lede">What &lt;b&gt;this&lt;/b&gt; is</p>' in html

    def test_no_lede_by_default(self):
        assert 'class="lede"' not in render_page(title="t", body="")

    def test_deterministic(self):
        assert render_page(title="t", body="x") == render_page(title="t", body="x")


class TestRenderTable:
    def test_headers_and_rows(self):
        df = pd.DataFrame({"pos": [1, 2], "name": ["Ada", "Bo"]})
        html = render_table(df)
        assert '<th scope="col"' in html
        assert ">pos</th>" in html
        assert ">name</th>" in html
        assert ">Ada</td>" in html

    def test_numeric_columns_are_right_aligned(self):
        df = pd.DataFrame({"n": [1, 2], "s": ["a", "b"]})
        html = render_table(df)
        assert '<th scope="col" class="num">n</th>' in html
        assert '<th scope="col">s</th>' in html
        assert '<td class="num">1</td>' in html

    def test_integral_floats_render_as_integers(self):
        df = pd.DataFrame({"n": [1.0, 2.5]})
        html = render_table(df)
        assert '<td class="num">1</td>' in html
        assert '<td class="num">2.5</td>' in html

    def test_nan_renders_empty_by_default(self):
        df = pd.DataFrame({"x": [float("nan"), 1.0]})
        html = render_table(df)
        assert "<td class=\"num\"></td>" in html

    def test_na_value_is_used_when_given(self):
        df = pd.DataFrame({"x": [float("nan")]})
        html = render_table(df, na_value="n/a")
        assert "<td class=\"num\">n/a</td>" in html

    def test_cell_content_is_escaped(self):
        df = pd.DataFrame({"x": ["<script>alert(1)</script>"]})
        html = render_table(df)
        assert "<script>alert(1)</script>" not in html
        assert "&lt;script&gt;" in html

    def test_index_column_renders_row_headers(self):
        df = pd.DataFrame({"v": [10, 20]}, index=pd.Index([7, 9], name="club"))
        html = render_table(df, index=True, index_label="Club")
        assert '<th scope="col">Club</th>' in html
        assert '<th scope="row">7</th>' in html

    def test_deterministic(self):
        df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
        assert render_table(df) == render_table(df)

    def test_club_name_linked_and_url_column_dropped(self):
        df = pd.DataFrame(
            {
                "Club name": ["Kilmarnock H&AC", "No Site Club"],
                "Website": ["https://kilmarnock.example/", ""],
                "pts": [10, 4],
            }
        )
        html = render_table(df, link=("Club name", "Website"))
        assert 'href="https://kilmarnock.example/"' in html
        assert 'target="_blank"' in html
        assert ">Kilmarnock H&amp;AC</a>" in html
        # club without a URL renders as plain text, no anchor
        assert "No Site Club" in html
        # the raw URL column is not shown
        assert "kilmarnock.example/\">https" not in html
        assert ">Website<" not in html

    def test_url_column_values_are_escaped_and_only_http(self):
        df = pd.DataFrame(
            {"Club name": ["X"], "Website": ["javascript:alert(1)"]}
        )
        html = render_table(df, link=("Club name", "Website"))
        assert "javascript:" not in html
        assert "<a" not in html

    def test_columns_rename_display_only(self):
        df = pd.DataFrame({"1": [22], "Total": [22]})
        html = render_table(df, columns={"1": "Event 1"})
        assert ">Event 1</th>" in html
        assert ">1</th>" not in html
