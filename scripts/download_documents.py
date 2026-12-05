"""Download the building-rules PDFs (Ministry of Local Government) and index them for the Docs server.

    python -m scripts.download_documents              download, update catalogue.csv, build the index
    python -m scripts.download_documents --no-index   only download and update catalogue.csv
    python -m scripts.download_documents --force      download again even if a file is already there
    (Docker: docker compose run --rm app python -m scripts.download_documents)

Steps:
  1. download every PDF in DOCUMENTS into docs_server/documents/ (files already there are kept)
  2. check each file really is a PDF and count the pages that have text
     (scanned pages are images: they cannot be searched without OCR)
  3. add or update one row per document in docs_server/documents/catalogue.csv
     (rows for other documents you added by hand are kept)
  4. build the search index (docs_server/build_index.py): passages are embedded with EMBED_MODEL
     (first time: the model is downloaded, ~1 GB) and stored in ChromaDB, plus a BM25 keyword index

Source: the regulations page of the Ministry of Local Government, https://www.molg.pna.ps/ar/categories/73/
To add a document later: add one entry to DOCUMENTS and run the script again.
"""
import argparse
import csv
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs_server" / "documents"
CATALOGUE = DOCS_DIR / "catalogue.csv"
COLUMNS = ["doc_id", "file_name", "title_ar", "title_en", "issuer", "year", "doc_type",
           "municipality", "language", "source_url"]
USER_AGENT = "PalGIS-Assistant/1.0 (university student project)"
MIN_PAGE_CHARS = 30   # same rule as build_index.py: fewer characters -> probably a scanned page

MOLG = "https://www.molg.pna.ps/uploads/files/"
CABINET = "مجلس الوزراء الفلسطيني"        # issuer as written at the top of each PDF
MINISTER = "وزير الحكم المحلي"

# One entry per document. file_name is a short ASCII name for the PDF on disk;
# url is the official download link exactly as published (Arabic is allowed, it is encoded for you).
DOCUMENTS = [
    {   # main document: test questions D1-D5 (setbacks, building ratios, licence documents, uses, floors)
        "doc_id": "MOLG-BLD-2011",
        "file_name": "molg_building_regulation_6_2011.pdf",
        "url": MOLG + "نظام الابنية والتنظيم للهيئات المحلية رقم (6) لسنة 2011_d44d4302b26845d091ec4e8e93243f22.pdf",
        "title_ar": "نظام الأبنية والتنظيم للهيئات المحلية رقم (6) لسنة 2011",
        "title_en": "Building and Planning Regulation for Local Authorities No. 6 of 2011",
        "issuer": CABINET, "year": "2011", "doc_type": "regulation", "municipality": "national", "language": "ar",
    },
    {   # amends the 2011 regulation (licensing requirements)
        "doc_id": "MOLG-BLD-2011-AMD-2020",
        "file_name": "molg_building_regulation_amendment_2020.pdf",
        "url": MOLG + "تعديل نظام الابنية_bc1f82349e1b47a1ae281dba80fbf68a.pdf",
        "title_ar": "قرار مجلس الوزراء رقم (15) لسنة 2020 بتعديل نظام الأبنية والتنظيم للهيئات المحلية",
        "title_en": "Cabinet Decision No. 15 of 2020 amending the Building and Planning Regulation for Local Authorities",
        "issuer": CABINET, "year": "2020", "doc_type": "regulation", "municipality": "national", "language": "ar",
    },
    {   # land outside master-plan boundaries
        "doc_id": "MOLG-OUTSIDE-2016",
        "file_name": "molg_outside_master_plans_1_2016.pdf",
        "url": MOLG + "نظام الابنية والتنظيم للاراضي خارج حدود المخططات الهيكلية رقم (1) لسنة 2016"
                      "_c944d8ef615a422f960b1e5e728585f5.pdf",
        "title_ar": "نظام الأبنية والتنظيم للأراضي خارج حدود المخططات الهيكلية رقم (1) لسنة 2016",
        "title_en": "Building and Planning Regulation for Land Outside Master-Plan Boundaries No. 1 of 2016",
        "issuer": CABINET, "year": "2016", "doc_type": "regulation", "municipality": "national", "language": "ar",
    },
    {   # amends the 2016 regulation
        "doc_id": "MOLG-OUTSIDE-2016-AMD-2018",
        "file_name": "molg_outside_master_plans_amendment_2018.pdf",
        "url": MOLG + "قرار مجلس الوزراء رقم (3) لسنة 2018 بتعديل نظام الابنية والتنظيم للاراضي خارج حدود "
                      "المخططات الهيكلية رقم (1) لسنة 2016_7c10153089c0409cbcf900d8fe2e3c52.pdf",
        "title_ar": "قرار مجلس الوزراء رقم (3) لسنة 2018 بتعديل نظام الأبنية والتنظيم للأراضي خارج حدود "
                    "المخططات الهيكلية رقم (1) لسنة 2016",
        "title_en": "Cabinet Decision No. 3 of 2018 amending the Regulation for Land Outside Master-Plan Boundaries",
        "issuer": CABINET, "year": "2018", "doc_type": "regulation", "municipality": "national", "language": "ar",
    },
    {   # parking requirements
        "doc_id": "MOLG-PARKING-2017",
        "file_name": "molg_vehicle_parking_3_2017.pdf",
        "url": MOLG + "نظام مواقف المركبات في مناطق الهيئات المحلية رقم (3) لسنة 2017"
                      "_a0c18abb0d644c42a802d0d4f2783bd9.pdf",
        "title_ar": "نظام مواقف المركبات في مناطق الهيئات المحلية رقم (3) لسنة 2017",
        "title_en": "Vehicle Parking Regulation in Local Authority Areas No. 3 of 2017",
        "issuer": MINISTER, "year": "2017", "doc_type": "regulation", "municipality": "national", "language": "ar",
    },
    {   # Ramallah's own building-permit conditions (municipality leaflet, ramallah-gis.ps).
        # The leaflet prints no year (the PDF file was made in 2014), so year is left empty.
        # Ramallah's 1999 master-plan regulations are listed on the site but have no PDF;
        # the nursery regulation PDF there is scanned (no text), so it is not added.
        "doc_id": "RAM-PERMIT-LEAFLET",
        "file_name": "ramallah_building_permit_leaflet.pdf",
        "url": "https://ramallah-gis.ps/userfiles/file/PDF/نشرة تعريفية بلدية رام الله.pdf",
        "title_ar": "نشرة تعريفية: شروط تراخيص البناء في بلدية رام الله",
        "title_en": "Information leaflet: building permit conditions in Ramallah Municipality",
        "issuer": "بلدية رام الله", "year": "", "doc_type": "guideline", "municipality": "Ramallah",
        "language": "ar",
    },
]


# ---------------------------------------------------------------- 1. download
def encoded(url: str) -> str:
    """The URL with Arabic letters, spaces and brackets percent-encoded (safe to download and to link)."""
    return quote(url, safe=":/")


def download(doc: dict, force: bool = False) -> str:
    """Save one PDF in docs_server/documents/. Returns 'downloaded', 'already there' or an error."""
    target = DOCS_DIR / doc["file_name"]
    if target.exists() and not force:
        return "already there"
    for attempt in range(1, 4):
        try:
            r = requests.get(encoded(doc["url"]), headers={"User-Agent": USER_AGENT}, timeout=90)
            r.raise_for_status()
            if not r.content.startswith(b"%PDF"):
                return f"error: not a PDF (server sent {r.headers.get('Content-Type', '?')})"
            part = target.with_suffix(".part")      # write to a temporary name first,
            part.write_bytes(r.content)             # so a failed download never leaves half a file
            part.replace(target)
            return f"downloaded ({len(r.content) / 1e6:.1f} MB)"
        except requests.RequestException as e:
            if attempt == 3:
                return f"error: {type(e).__name__}: {str(e)[:120]}"
            time.sleep(3 * attempt)  # wait a little, then try again


# ---------------------------------------------------------------- 2. check text
def text_pages(path: Path) -> tuple[int, int]:
    """(number of pages, number of pages with text)."""
    import pymupdf as fitz
    with fitz.open(path) as pdf:
        with_text = sum(len(page.get_text("text").strip()) >= MIN_PAGE_CHARS for page in pdf)
        return pdf.page_count, with_text


# ---------------------------------------------------------------- 3. catalogue
def update_catalogue(docs: list[dict]) -> None:
    """Add or replace the rows of these documents; keep every other row."""
    rows = []
    if CATALOGUE.exists():
        with open(CATALOGUE, encoding="utf-8-sig") as f:
            rows = [r for r in csv.DictReader(f) if r.get("doc_id")]
    ours = {d["doc_id"]: {**{c: d.get(c, "") for c in COLUMNS}, "source_url": encoded(d["url"])} for d in docs}
    rows = [ours.pop(r["doc_id"], r) for r in rows] + list(ours.values())
    with open(CATALOGUE, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel shows Arabic correctly
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- main
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--force", action="store_true", help="download again even if the file exists")
    p.add_argument("--no-index", action="store_true", help="do not build the search index")
    args = p.parse_args()

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    ready = []
    print(f"Downloading {len(DOCUMENTS)} documents into {DOCS_DIR}")
    for doc in DOCUMENTS:
        status = download(doc, args.force)
        line = f"  [{doc['doc_id']}] {doc['file_name']}: {status}"
        path = DOCS_DIR / doc["file_name"]
        if path.exists() and not status.startswith("error"):
            pages, with_text = text_pages(path)
            line += f" - {pages} pages, {with_text} with text"
            if with_text == 0:
                line += "  !! scanned (images only): needs OCR, nothing to search"
            elif with_text < pages:
                line += f"  ({pages - with_text} scanned pages will be skipped)"
            ready.append(doc)
        print(line)

    if not ready:
        print("No documents available - nothing to catalogue or index.")
        sys.exit(1)
    update_catalogue(ready)
    print(f"catalogue.csv updated: {len(ready)} documents")

    if args.no_index:
        print("Skipping the index (--no-index). It is rebuilt automatically when the app starts.")
        sys.exit(1 if len(ready) < len(DOCUMENTS) else 0)
    from docs_server import build_index  # imported here: loads PyMuPDF, ChromaDB and the embedding model
    print("Building the search index (first time: downloading the embedding model, ~1 GB)...", flush=True)
    result = build_index.build()
    print(f"Indexed {result['documents']} catalogue documents -> {result['passages']} passages")
    for row in result["report"]:
        print(f"  {row['file_name']}: {row['status']} ({row['pages']} pages, {row['passages']} passages"
              + (f", scanned pages: {row['flagged_pages']}" if row["flagged_pages"] else "") + ")")
    print(f"Report: {build_index.REPORT}")
    if len(ready) < len(DOCUMENTS):
        print(f"WARNING: {len(DOCUMENTS) - len(ready)} document(s) could not be downloaded (see above).")
        sys.exit(1)


if __name__ == "__main__":
    main()
