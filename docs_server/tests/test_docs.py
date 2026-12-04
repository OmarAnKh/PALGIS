"""Tests for the Docs (RAG) pipeline, using a tiny generated PDF and the 'fake' embedder
(so no model download is needed)."""
import csv
import importlib

from pathlib import Path

import pymupdf as fitz
import pytest

from docs_server import build_index as bi

PAGE1 = """<p>نظام الأبنية والتنظيم للهيئات المحلية</p>
<p>المادة 5 الارتدادات</p>
<p>تكون الارتدادات في منطقة سكن أ ثلاثة أمتار أمامي ومترين جانبي.</p>
<p>المادة 6 نسبة البناء</p>
<p>النسبة المئوية المسموح بها للبناء في منطقة سكن ب أربعون بالمئة.</p>"""
PAGE2 = """<p>نظام الأبنية والتنظيم للهيئات المحلية</p>
<p>المادة 9 رخصة البناء</p>
<p>الوثائق المطلوبة للحصول على رخصة بناء: سند الملكية ومخطط موقع ومخططات معمارية.</p>"""


FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


@pytest.fixture()
def docs(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBED_MODEL", "fake")
    d = tmp_path / "documents"
    d.mkdir()
    if not FONT.exists():
        pytest.skip("Arabic test font (fonts-dejavu-core) not installed")
    pdf = fitz.open()
    css = "@font-face {font-family: dv; src: url(DejaVuSans.ttf);} * {font-family: dv;}"
    for html in (PAGE1, PAGE2):
        page = pdf.new_page()
        page.insert_htmlbox(fitz.Rect(40, 40, 560, 800), f'<div dir="rtl">{html}</div>',
                            css=css, archive=fitz.Archive(str(FONT.parent)))
    pdf.new_page()  # empty page -> should be flagged as scanned
    pdf.save(d / "rules.pdf")
    with open(d / "catalogue.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "file_name", "title_ar", "title_en", "issuer", "year", "doc_type",
                    "municipality", "language", "source_url"])
        w.writerow(["DOC1", "rules.pdf", "نظام الأبنية التجريبي", "Test building rules", "Test", "2020",
                    "regulation", "national", "ar", "https://example.org"])
    index = tmp_path / "index"
    result = bi.build(d, index, tmp_path / "report.csv")
    monkeypatch.setenv("DOCS_INDEX_DIR", str(index))
    monkeypatch.setenv("DOCS_MIN_SIMILARITY", "0.2")
    from docs_server import server
    server = importlib.reload(server)
    return result, server, tmp_path


def test_split_prefers_article_boundaries():
    text = "مقدمة\nالمادة 1 تعريفات\nنص أول\nالمادة 2 الترخيص\nنص ثان"
    passages = bi.make_passages(text)
    assert [p["article"] for p in passages] == [None, "1", "2"]


def test_long_block_is_cut_with_overlap():
    words = " ".join(f"w{i}" for i in range(1000))
    passages = bi.make_passages(words)
    assert len(passages) >= 3
    assert passages[1]["text"].split()[0] == f"w{bi.MAX_WORDS - bi.OVERLAP}"


def char(c: str, x0: float, x1: float) -> dict:
    """One letter as PyMuPDF 'rawdict' gives it (only the parts we use)."""
    return {"c": c, "bbox": (x0, 0, x1, 10)}


def test_ligature_letters_are_put_back_in_order():
    # «الأ»: alef, then ONE glyph for lam+hamza-alef, given as zero-width «أ» + «ل» (reversed)
    chars = [char("ا", 100, 102), char("أ", 100, 100), char("ل", 95, 100)]
    assert "".join(c["c"] for c in bi.fix_ligatures(chars)) == "الأ"
    # a diacritic (tanween) is zero-width too, but is already in the right place
    chars = [char("د", 20, 25), char("ا", 18, 20), char("ً", 18, 18), char(" ", 15, 18)]
    assert "".join(c["c"] for c in bi.fix_ligatures(chars)) == "داً "


def test_line_is_rebuilt_right_to_left_with_numbers():
    # «رقم (6) لسنة 2011م» laid out right to left; the year's digits run left to right
    layout = [("ر", 99), ("ق", 98), ("م", 97), (" ", 96), ("(", 95), ("6", 94), (")", 93), (" ", 92),
              ("ل", 91), ("س", 90), ("ن", 89), ("ة", 88), (" ", 87),
              ("2", 83), ("0", 84), ("1", 85), ("1", 86), ("م", 82)]
    chars = [char(c, x, x + 1) for c, x in layout]
    scrambled = chars[13:] + chars[:13]  # PyMuPDF may give the parts of the line in another order
    assert bi.line_text({"spans": [{"chars": scrambled}]}) == "رقم (6) لسنة 2011م"
    latin = [char(c, i, i + 1) for i, c in enumerate("Page 5")]
    assert bi.line_text({"spans": [{"chars": latin}]}) == "Page 5"


def test_article_heading_with_tatweel_and_carried_article():
    assert bi.article_start("مـادة (12)").group(2) == "12"
    # a page that continues article 7 from the previous page
    passages = bi.make_passages("تابع النص\nمادة (8)\nنص جديد", article="7")
    assert [p["article"] for p in passages] == ["7", "8"]


def test_table_row_is_its_own_passage():
    # rows of an annex table (after the last article): one passage each, cited by page only
    text = "الجدول رقم (2)\n• سكن أ — نسبة البناء: %36\n• سكن ب — نسبة البناء: %42"
    passages = bi.make_passages(text, article="96")
    assert [p["text"] for p in passages] == ["الجدول رقم (2)", "• سكن أ — نسبة البناء: %36",
                                             "• سكن ب — نسبة البناء: %42"]
    assert all(p["article"] is None for p in passages)


def test_reversed_line_is_fixed():
    line, fixed = bi.fix_reversed_line("ءانبلا يف ةقطنم نكس")
    assert fixed and line.startswith("سكن")


def test_index_report_flags_scanned_page(docs):
    result, _, tmp = docs
    row = result["report"][0]
    assert row["pages"] == 3 and row["flagged_pages"] == "3" and row["passages"] >= 2
    assert (tmp / "report.csv").exists()


def test_search_returns_page_and_article(docs):
    _, server, _ = docs
    out = server.search_documents("ما هي الارتدادات المطلوبة في منطقة سكن أ")
    assert out["status"] == "ok"
    top = out["passages"][0]
    assert top["page"] == 1 and top["article"] == "5" and top["title_ar"] == "نظام الأبنية التجريبي"
    out = server.search_documents("الوثائق المطلوبة رخصة بناء")
    assert out["passages"][0]["page"] == 2


def test_no_match_and_get_passage(docs, monkeypatch):
    _, server, _ = docs
    monkeypatch.setattr(server, "MIN_SIMILARITY", 0.99)
    assert server.search_documents("محطة وقود على سطح القمر")["status"] == "no_match"
    assert "رخصة" in server.get_passage("DOC1", 2)["text"]
    assert server.get_passage("DOC1", 99)["status"] == "not_available"
    assert server.list_documents()["documents"][0]["pages"] == 3
