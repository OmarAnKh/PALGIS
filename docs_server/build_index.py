"""Build the search index for the rules and instructions PDFs.

Run once, and again whenever documents change:
    python -m docs_server.build_index
(The Docker start script runs it automatically when the PDFs or catalogue change.)

Steps (one function each, top to bottom):
  1. read each PDF page by page (PyMuPDF), keeping page numbers; each line is rebuilt
     from the letters' positions so Arabic reads in the right order (chars_text), and
     ruled tables are written one row per line with their column headings (table_rows)
  2. flag scanned pages (almost no text) - no OCR
  3. clean text: fix reversed Arabic lines, drop repeated headers/footers
  4. split into passages (~300-500 words, 50-word overlap), preferring article boundaries
  5. embed passages and store them in ChromaDB (docs_server/index/)
  6. build a BM25 keyword index and save it with pickle
  7. write docs_server/index_report.csv
"""
import csv
import json
import pickle
import re
import shutil
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf as fitz  # PyMuPDF
from rank_bm25 import BM25Okapi

from common.text import normalize, tokenize
from docs_server import embedder

HERE = Path(__file__).parent
DOCS_DIR = HERE / "documents"
INDEX_DIR = HERE / "index"
REPORT = HERE / "index_report.csv"

# Raise this number when the reading, splitting or tokenizing code changes: old indexes are then rebuilt.
# 2 = lines rebuilt from letter positions, tables row by row, light stemming for keyword search
# 3 = every table row is its own passage
INDEX_VERSION = 3
MIN_PAGE_CHARS = 30        # fewer characters than this -> probably a scanned page
MAX_WORDS, OVERLAP = 450, 50
TATWEEL = "\u0640"         # stretching stroke, e.g. «مـادة» = «مادة»: only decoration
# removed from the text: tatweel and invisible marks (zero-width spaces/joiners, direction marks)
INVISIBLE = re.compile("[\u0640\u200b-\u200f\u202a-\u202e\ufeff]")
ARTICLE_START = re.compile(r"^\s*(المادة|مادة|البند|بند)\s*(?:رقم\s*)?[\(\[]?\s*([0-9٠-٩]+|[ء-ي]+)")
# a line that is only a table/annex heading, e.g. «الجدول رقم (2)»: what follows is not part of an article
ANNEX_HEADING = re.compile(r"^\s*(الجدول|جدول|الملحق|ملحق)\s*(رقم)?\s*[\(\[]?\s*[0-9٠-٩]*\s*[\)\]]?\s*$")
NUMBERED_CLAUSE = re.compile(r"^\s*[\(\[]?[0-9٠-٩]{1,3}[\)\]\.\-]\s+")
TABLE_ROW = "• "           # start of each table row line (see table_rows); a passage never cuts a row
PAGE_NUMBER_LINE = re.compile(r"^\s*[-–]?\s*([0-9٠-٩]{1,4})\s*[-–]?\s*$")
# common short words as they look when Arabic comes out reversed (في, من, على, أن, التي)
REVERSED_HINTS = {"يف", "نم", "ىلع", "نا", "يتلا"}
NORMAL_HINTS = {"في", "من", "على", "ان", "التي"}


# ---------------------------------------------------------------- 0. catalogue
def read_catalogue(docs_dir: Path = DOCS_DIR) -> list[dict]:
    path = docs_dir / "catalogue.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return [row for row in csv.DictReader(f) if row.get("doc_id")]


# ---------------------------------------------------------------- 1-3. read and clean
def article_start(line: str):
    """Match an article heading such as «مادة (5)» or «المادة 12» at the start of a line."""
    return ARTICLE_START.match(line.replace(TATWEEL, ""))


DIACRITICS = {chr(c) for c in range(0x064B, 0x0653)} | {"\u0670"}  # tashkeel: zero-width by nature
LEFT_TO_RIGHT_RUN = re.compile(r"[0-9A-Za-z٠-٩](?:[0-9A-Za-z٠-٩./,:\-]*[0-9A-Za-z٠-٩])?")


def _zero_width(c: dict) -> bool:
    return abs(c["bbox"][2] - c["bbox"][0]) < 0.01


def fix_ligatures(chars: list[dict]) -> list[dict]:
    """Many Arabic PDFs draw letter pairs as ONE glyph (لا، لأ، مج، لح، الله ...). PyMuPDF gives such a
    glyph as zero-width letters followed by one letter that has the width - in REVERSED order
    (e.g. «األبنية» instead of «الأبنية»). Put each such group back in order.
    Diacritics are zero-width too but are already in the right place, so they are left alone."""
    out, i = [], 0
    while i < len(chars):
        j = i
        while j < len(chars) - 1 and _zero_width(chars[j]) and chars[j]["c"].strip() \
                and chars[j]["c"] not in DIACRITICS:
            j += 1
        group = chars[i:j + 1]
        if len(group) > 1:  # a ligature: reverse it and give every letter the glyph's position
            out += [{**c, "bbox": group[-1]["bbox"]} for c in reversed(group)]
        else:
            out += group
        i = j + 1
    return out


def chars_text(chars: list[dict]) -> str:
    """Text of the letters of one line (PyMuPDF 'rawdict' chars), in reading order.
    PyMuPDF can put the parts of a right-to-left line in the wrong order around numbers
    (e.g. «م2011 ) لسنة6( قرار» for «قرار ... رقم (6) لسنة 2011م»). So for Arabic lines we
    sort the letters by position, right to left, then turn numbers and Latin words back
    to left-to-right."""
    chars = fix_ligatures(chars)
    if not any("\u0600" <= c["c"] <= "\u06FF" for c in chars):
        return "".join(c["c"] for c in chars)  # no Arabic: keep the order as it is
    by_position = sorted(chars, key=lambda c: -round(c["bbox"][2], 1))  # right edge, right to left
    text = "".join(c["c"] for c in by_position)
    return LEFT_TO_RIGHT_RUN.sub(lambda m: m.group(0)[::-1], text)


def line_text(line: dict) -> str:
    """Text of one PyMuPDF 'rawdict' line, in reading order (see chars_text)."""
    return chars_text([c for span in line["spans"] for c in span["chars"]])


def _inside(c: dict, box) -> bool:
    """Is the centre of this letter inside the box (x0, y0, x1, y1)?"""
    x, y = (c["bbox"][0] + c["bbox"][2]) / 2, (c["bbox"][1] + c["bbox"][3]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def cell_text(lines: list[list[dict]], box) -> str:
    """Text inside one table cell (a cell can hold several lines). `lines` = letters of each page line."""
    parts = [chars_text([c for c in line if _inside(c, box)]).strip() for line in lines]
    return " ".join(p for p in parts if p)


def table_rows(table, lines: list[list[dict]]) -> list[str]:
    """A ruled table as text: one line per row, every value labelled with its column heading, e.g.
    «سكن أ — الحد الأعلى للنسبة المئوية للبناء: %36، ...، الحد الأدنى للارتداد الأمامي (م): 5».
    This way a passage that holds one row still says what each number means."""
    texts = [[cell_text(lines, box) if box else "" for box in row.cells] for row in table.rows]
    filled = lambda row: [t for t in row if t]
    # heading rows: the rows above the first row with numbers in two or more cells
    first_data = next((i for i, row in enumerate(texts)
                       if sum(bool(re.search(r"[0-9٠-٩]", t)) for t in row) >= 2), len(texts))
    # x-centre of every column (from a data row without merged cells)
    sample = next((row.cells for row in table.rows[first_data:] if all(row.cells)), table.rows[-1].cells)
    centres = [(box[0] + box[2]) / 2 if box else -1 for box in sample]
    names, out = [""] * len(centres), []
    for row, row_texts in zip(table.rows[:first_data], texts[:first_data]):
        if len(filled(row_texts)) == 1:       # a title or sub-heading spanning the table
            out += filled(row_texts)
            continue
        for box, text in zip(row.cells, row_texts):   # a heading cell can span several columns
            if box and text:
                for j, x in enumerate(centres):
                    if box[0] <= x <= box[2]:
                        names[j] = " ".join(f"{names[j]} {text}".replace(TATWEEL, "").split())
    right_to_left = sorted(range(len(centres)), key=lambda j: -centres[j])
    for row_texts in texts[first_data:]:
        values = [(names[j], row_texts[j]) for j in right_to_left if row_texts[j]]
        if len(values) <= 1:                   # a sub-heading row, e.g. «ب- المكاتب»
            out += [v for _, v in values]
            continue
        label = values[0][1]                   # first column (right-most): what the row is about
        out.append(TABLE_ROW + f"{label} — " + "، ".join(f"{n}: {v}" if n else v for n, v in values[1:]))
    return out


def page_lines(page) -> list[str]:
    """All text lines of a page, top to bottom. A ruled table comes out one row per line (table_rows)."""
    blocks = page.get_text("rawdict", sort=True)["blocks"]  # sort: top to bottom (not file order)
    raw = [line for block in blocks for line in block.get("lines", [])]
    letters = [[c for span in line["spans"] for c in span["chars"]] for line in raw]
    try:
        tables = [t for t in page.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
    except Exception:  # noqa: BLE001 - table detection is a bonus; never fail the whole page
        tables = []
    waiting = sorted(tables, key=lambda t: t.bbox[1])  # tables not yet written, top first
    out = []
    for line, line_letters in zip(raw, letters):
        while waiting and line["bbox"][1] >= waiting[0].bbox[3]:  # first line below a table
            out += table_rows(waiting.pop(0), letters)
        outside = [c for c in line_letters if not any(_inside(c, t.bbox) for t in tables)]
        if outside:
            out.append(chars_text(outside))
    for t in waiting:                                   # tables at the bottom of the page
        out += table_rows(t, letters)
    return out


def fix_reversed_line(line: str) -> tuple[str, bool]:
    """If a line looks like reversed Arabic, flip it. Returns (line, was_fixed)."""
    words = set(line.split())
    if len(words & REVERSED_HINTS) > len(words & NORMAL_HINTS):
        return " ".join(w[::-1] for w in reversed(line.split())), True
    return line, False


def read_pdf(path: Path) -> list[dict]:
    """Return one dict per page: page, printed_page, text, scanned, reversed_fixed."""
    pages = []
    with fitz.open(path) as pdf:
        for i, page in enumerate(pdf):
            raw = page_lines(page)
            lines, fixed = [], 0
            for line in raw:
                # NFKC folds Arabic "presentation forms" (e.g. ﺭﺧﺼﺔ) back to normal letters
                line = unicodedata.normalize("NFKC", line)
                line = " ".join(INVISIBLE.sub("", line).split())  # drop tatweel, extra spaces
                line, was_fixed = fix_reversed_line(line)
                fixed += was_fixed
                if line:
                    lines.append(line)
            printed = None
            for candidate in (lines[:1] + lines[-1:]):  # page number at top or bottom
                m = PAGE_NUMBER_LINE.match(candidate)
                if m:
                    printed = int(m.group(1).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
            pages.append({"page": i + 1, "printed_page": printed, "lines": lines,
                          "scanned": len("".join(raw).strip()) < MIN_PAGE_CHARS, "reversed_fixed": fixed})
    return pages


def remove_headers_footers(pages: list[dict]) -> None:
    """Drop lines that repeat on more than half of the pages (headers, footers, page numbers)."""
    if len(pages) < 3:
        for p in pages:
            p["text"] = "\n".join(l for l in p["lines"] if not PAGE_NUMBER_LINE.match(l))
        return
    key = lambda l: re.sub(r"[0-9٠-٩]+", "#", normalize(l))
    counts = Counter(k for p in pages for k in {key(l) for l in p["lines"][:3] + p["lines"][-3:]})
    repeated = {k for k, c in counts.items() if c > len(pages) / 2}
    for p in pages:
        p["text"] = "\n".join(l for l in p["lines"]
                              if article_start(l)  # never drop an article heading
                              or (key(l) not in repeated and not PAGE_NUMBER_LINE.match(l)))


# ---------------------------------------------------------------- 4. split into passages
def split_into_blocks(text: str, article: str | None = None) -> list[dict]:
    """Split page text at article starts. Each block: {'article': str|None, 'text': str}.
    `article` is the article the page starts in (articles often continue from the previous page)."""
    blocks, current = [], []
    for line in text.splitlines():
        m = article_start(line)
        annex = ANNEX_HEADING.match(line.replace(TATWEEL, ""))
        new_block = m or annex or NUMBERED_CLAUSE.match(line) or line.startswith(TABLE_ROW)
        if new_block and current:
            blocks.append({"article": article, "text": "\n".join(current)})
            current = []
        if m:
            article = m.group(2)
        elif annex:
            article = None  # a table or annex after the articles: cite it by page only
        current.append(line)
    if current:
        blocks.append({"article": article, "text": "\n".join(current)})
    return blocks


def make_passages(text: str, article: str | None = None) -> list[dict]:
    """Group blocks into passages of at most MAX_WORDS words.
    A new article starts a new passage; a very long block is cut with OVERLAP words overlap.
    `article` is the article the page starts in (from the previous page)."""
    passages, buf, buf_article = [], [], None

    def flush():
        if buf:
            passages.append({"article": buf_article, "text": " ".join(buf)})

    for block in split_into_blocks(text, article):
        words = block["text"].split()
        new_article = block["article"] != buf_article  # also after an annex heading (article None)
        is_row = block["text"].startswith(TABLE_ROW)   # one table row = one short, exact passage
        if buf and (new_article or is_row or len(buf) + len(words) > MAX_WORDS):
            flush()
            buf = []
        buf_article = block["article"] if not buf else buf_article
        while len(words) > MAX_WORDS:  # long block: cut it with overlap
            passages.append({"article": block["article"], "text": " ".join(words[:MAX_WORDS])})
            words = words[MAX_WORDS - OVERLAP:]
        buf.extend(words)
        if is_row:          # nothing else joins a table row
            flush()
            buf = []
    flush()
    return passages


# ---------------------------------------------------------------- 5-7. index and report
def build(docs_dir: Path = DOCS_DIR, index_dir: Path = INDEX_DIR, report_path: Path = REPORT) -> dict:
    import chromadb  # imported here so the rest of the file is quick to test

    catalogue = read_catalogue(docs_dir)
    report, passages, pages_text = [], [], {}

    listed = {d["file_name"] for d in catalogue}
    for pdf in sorted(docs_dir.glob("*.pdf")):
        if pdf.name not in listed:
            report.append({"doc_id": "", "file_name": pdf.name, "title": "", "pages": 0, "passages": 0,
                           "flagged_pages": "", "reversed_lines_fixed": 0,
                           "status": "skipped: not in catalogue.csv"})

    for doc in catalogue:
        path = docs_dir / doc["file_name"]
        if not path.exists():
            report.append({"doc_id": doc["doc_id"], "file_name": doc["file_name"], "title": doc.get("title_ar", ""),
                           "pages": 0, "passages": 0, "flagged_pages": "", "reversed_lines_fixed": 0,
                           "status": "missing file"})
            continue
        pages = read_pdf(path)
        remove_headers_footers(pages)
        n_before = len(passages)
        article = None  # the article we are in; carried to the next page
        for p in pages:
            pages_text[(doc["doc_id"], p["page"])] = p["text"]
            if p["scanned"]:
                continue
            page_passages = make_passages(p["text"], article)
            if page_passages:
                article = page_passages[-1]["article"]
            for i, ps in enumerate(page_passages):
                passages.append({
                    "id": f'{doc["doc_id"]}-p{p["page"]}-{i}', "text": ps["text"],
                    "norm": normalize(ps["text"]), "doc_id": doc["doc_id"],
                    "title_ar": doc.get("title_ar", ""), "title_en": doc.get("title_en", ""),
                    "issuer": doc.get("issuer", ""), "year": doc.get("year", ""),
                    "doc_type": doc.get("doc_type", ""), "municipality": doc.get("municipality", "national"),
                    "page": p["page"], "printed_page": p["printed_page"] or "",
                    "article": ps["article"] or "", "source_url": doc.get("source_url", "")})
        flagged = [str(p["page"]) for p in pages if p["scanned"]]
        report.append({"doc_id": doc["doc_id"], "file_name": doc["file_name"], "title": doc.get("title_ar", ""),
                       "pages": len(pages), "passages": len(passages) - n_before,
                       "flagged_pages": " ".join(flagged),
                       "reversed_lines_fixed": sum(p["reversed_fixed"] for p in pages),
                       "status": "scanned - needs OCR" if flagged and len(flagged) == len(pages) else "ok"})

    # fresh index every time (simple and safe): empty the folder, but keep the folder itself,
    # because in Docker it is a mounted volume, which cannot be deleted
    index_dir.mkdir(parents=True, exist_ok=True)
    for item in index_dir.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    if passages:
        vectors = embedder.embed_passages([p["text"] for p in passages])
        client = chromadb.PersistentClient(path=str(index_dir / "chroma"),
                                           settings=chromadb.Settings(anonymized_telemetry=False))
        col = client.create_collection("passages", metadata={"hnsw:space": "cosine"})
        meta_keys = ["doc_id", "title_ar", "title_en", "issuer", "year", "doc_type",
                     "municipality", "page", "printed_page", "article", "source_url"]
        for start in range(0, len(passages), 500):
            chunk = passages[start:start + 500]
            col.add(ids=[p["id"] for p in chunk], documents=[p["text"] for p in chunk],
                    embeddings=[v.tolist() for v in vectors[start:start + 500]],
                    metadatas=[{k: p[k] for k in meta_keys} for p in chunk])
    bm25 = BM25Okapi([tokenize(p["text"]) for p in passages]) if passages else None
    with open(index_dir / "store.pkl", "wb") as f:
        pickle.dump({"passages": passages, "bm25": bm25, "pages": pages_text,
                     "catalogue": catalogue, "embed_model": embedder.model_name()}, f)
    (index_dir / "manifest.json").write_text(json.dumps(current_manifest(docs_dir), indent=1))

    with open(report_path, "w", encoding="utf-8", newline="") as f:
        cols = ["doc_id", "file_name", "title", "pages", "passages", "flagged_pages", "reversed_lines_fixed", "status"]
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerows(report)
    return {"documents": len(catalogue), "passages": len(passages), "report": report}


def current_manifest(docs_dir: Path = DOCS_DIR) -> dict:
    """File names + modification times; used to know when the index must be rebuilt."""
    files = sorted(list(docs_dir.glob("*.pdf")) + [docs_dir / "catalogue.csv"])
    return {"files": {f.name: f.stat().st_mtime for f in files if f.exists()},
            "embed_model": embedder.model_name(), "index_version": INDEX_VERSION}


def index_is_stale(docs_dir: Path = DOCS_DIR, index_dir: Path = INDEX_DIR) -> bool:
    manifest = index_dir / "manifest.json"
    if not manifest.exists():
        return True
    return json.loads(manifest.read_text()) != json.loads(json.dumps(current_manifest(docs_dir)))


if __name__ == "__main__":
    result = build()
    print(f"Indexed {result['documents']} catalogue documents -> {result['passages']} passages")
    for row in result["report"]:
        print(f"  {row['file_name']}: {row['status']} ({row['pages']} pages, {row['passages']} passages"
              + (f", scanned pages: {row['flagged_pages']}" if row["flagged_pages"] else "") + ")")
    print(f"Report written to {REPORT}")
