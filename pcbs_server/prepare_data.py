"""Convert the official PCBS Excel tables you downloaded into the CSV files the PCBS server reads.

HOW TO USE
1. Download the PCBS Excel tables and save them in pcbs_server/raw/.
2. Edit the SETTINGS section below: file names, sheet names, header row and
   which Excel column holds which value. Nothing else should need changing.
3. Run:  python -m pcbs_server.prepare_data
   (with Docker:  docker compose run --rm app python -m pcbs_server.prepare_data)
4. The script REPLACES the SAMPLE rows in pcbs_server/data/*.csv.
   localities.csv is NOT generated: edit it by hand (codes, names, lat/lon, spellings).

A table whose file is missing is skipped, so you can convert one table at a time.
"""
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parent / "raw"
OUT = Path(__file__).parent / "data"

# =============================== SETTINGS (edit me) ===============================
POPULATION = {
    "file": "population_projections.xlsx",
    "sheet": 0,             # sheet name or index
    "header_row": 0,        # row (0-based) with the column titles
    "code_column": "Locality Code",
    # Excel column -> year. Years 2018+ are marked as projections automatically.
    "year_columns": {str(y): y for y in range(2017, 2027)},
    "source_title": "PCBS – Projected mid-year population by locality 2017-2026",
    "source_url": "https://www.pcbs.gov.ps/",
}

CENSUS = {
    "file": "census_2017.xlsx",
    "sheet": 0,
    "header_row": 0,
    "code_column": "Locality Code",
    # Excel column -> (our indicator name, unit)
    "columns": {
        "Total Population": ("pop_total", "persons"),
        "Age 5-9": ("age_5_9", "persons"),
        "Age 10-14": ("age_10_14", "persons"),
        "Occupied Housing Units": ("housing_occupied_total", "housing units"),
        "Apartments": ("housing_apartments", "housing units"),
    },
    "source_title": "PCBS – Population, Housing and Establishments Census 2017",
    "source_url": "https://www.pcbs.gov.ps/",
}

ENROLMENT = {
    "file": "basic_stage_enrolment.xlsx",
    "sheet": 0,
    "header_row": 0,
    "governorate_column": "Governorate",
    "school_year": "2024/2025",
    "students_column": "Basic Stage Students",
    "source_title": "PCBS – Students in basic stage by governorate 2024/2025",
    "source_url": "https://www.pcbs.gov.ps/",
}
# ================================================================================


def _load(cfg: dict):
    path = RAW / cfg["file"]
    if not path.exists():
        print(f"skip: {path} not found")
        return None
    df = pd.read_excel(path, sheet_name=cfg["sheet"], header=cfg["header_row"])
    df.columns = [str(c).strip() for c in df.columns]
    return df


def convert_population():
    df = _load(POPULATION)
    if df is None:
        return
    rows = []
    for _, r in df.iterrows():
        for col, year in POPULATION["year_columns"].items():
            if col in df.columns and pd.notna(r[col]):
                rows.append({"pcbs_code": str(r[POPULATION["code_column"]]).strip(), "year": year,
                             "population": int(round(float(r[col]))),
                             "data_type": "census" if year == 2017 else "projection",
                             "source_title": POPULATION["source_title"], "source_url": POPULATION["source_url"]})
    pd.DataFrame(rows).to_csv(OUT / "population.csv", index=False, encoding="utf-8")
    print(f"population.csv: {len(rows)} rows")


def convert_census():
    df = _load(CENSUS)
    if df is None:
        return
    rows = []
    for _, r in df.iterrows():
        for col, (indicator, unit) in CENSUS["columns"].items():
            if col in df.columns and pd.notna(r[col]):
                rows.append({"pcbs_code": str(r[CENSUS["code_column"]]).strip(), "indicator": indicator,
                             "value": float(r[col]), "unit": unit,
                             "source_title": CENSUS["source_title"], "source_url": CENSUS["source_url"]})
    pd.DataFrame(rows).to_csv(OUT / "census_2017.csv", index=False, encoding="utf-8")
    print(f"census_2017.csv: {len(rows)} rows")


def convert_enrolment():
    df = _load(ENROLMENT)
    if df is None:
        return
    rows = [{"governorate": str(r[ENROLMENT["governorate_column"]]).strip(),
             "school_year": ENROLMENT["school_year"],
             "basic_stage_students": int(r[ENROLMENT["students_column"]]),
             "source_title": ENROLMENT["source_title"], "source_url": ENROLMENT["source_url"]}
            for _, r in df.iterrows() if pd.notna(r[ENROLMENT["students_column"]])]
    pd.DataFrame(rows).to_csv(OUT / "enrolment.csv", index=False, encoding="utf-8")
    print(f"enrolment.csv: {len(rows)} rows")


if __name__ == "__main__":
    convert_population()
    convert_census()
    convert_enrolment()
    print("Done. Check that no row still says 'SAMPLE' in source_title.")
