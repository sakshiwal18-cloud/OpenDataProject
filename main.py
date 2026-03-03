import json
import os
import requests
from datetime import date
from portals import PORTALS


HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json"
}

MAX_RETRIES = 3


# ---------------- SAFE REQUEST ---------------- #

def safe_get(url, params=None):
    for _ in range(MAX_RETRIES):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=60)

            if r.status_code != 200:
                continue

            if "application/json" not in r.headers.get("Content-Type", ""):
                continue

            return r.json()

        except Exception:
            continue

    return None


# ---------------- SAFE CKAN FETCH ---------------- #

def fetch_ckan(api_url):

    start = 0
    rows = 100
    all_results = []

    while True:

        params = {"rows": rows, "start": start}
        data = safe_get(api_url, params)

        if not data:
            return None

        results = data.get("result", {}).get("results", [])

        if not results:
            break

        all_results.extend(results)

        if len(results) < rows:
            break

        start += rows

    return normalize_ckan(all_results)


def normalize_ckan(datasets):
    normalized = []

    for d in datasets:
        normalized.append({
            "groups": d.get("groups", []),
            "tags": d.get("tags", []),
            "resources": d.get("resources", [])
        })

    return normalized


# ---------------- GOVDATA FALLBACK ---------------- #

def fetch_from_govdata(state_name):

    govdata_api = "https://www.govdata.de/ckan/api/3/action/package_search"

    start = 0
    rows = 500
    all_results = []

    while True:

        params = {
            "q": state_name,
            "rows": rows,
            "start": start
        }

        data = safe_get(govdata_api, params)

        if not data:
            break

        results = data.get("result", {}).get("results", [])

        if not results:
            break

        all_results.extend(results)

        if len(results) < rows:
            break

        start += rows

    return normalize_ckan(all_results)


# ---------------- FETCH LOGIC ---------------- #

def fetch_datasets(state, url):

    if "/api/3/action/package_search" in url:
        print("  ✔ CKAN detected")
        data = fetch_ckan(url)

        if data is not None:
            return data

        print("  ➜ CKAN failed, using GovData fallback")
        return fetch_from_govdata(state)

    print("  ➜ Using GovData fallback")
    return fetch_from_govdata(state)


# ---------------- STATISTICS ---------------- #

def generate_statistics(state, base_url):

    datasets = fetch_datasets(state, base_url)

    total = len(datasets)

    gov_public = 0
    science = 0

    csv_count = 0
    rdf_count = 0
    json_count = 0
    xlsx_count = 0
    pdf_count = 0

    rdf_keywords = ["RDF", "TTL", "LD+JSON", "RDF+XML", "TURTLE", "N3"]

    for dataset in datasets:

        for group in dataset.get("groups", []):
            title = str(group).lower()
            if "regierung" in title or "public" in title:
                gov_public += 1
            if "wissenschaft" in title or "science" in title:
                science += 1

        for tag in dataset.get("tags", []):
            tag_name = str(tag).lower()
            if "regierung" in tag_name or "public" in tag_name:
                gov_public += 1
            if "wissenschaft" in tag_name or "science" in tag_name:
                science += 1

        for res in dataset.get("resources", []):
            fmt = str(res.get("format", "")).upper()

            if "CSV" in fmt:
                csv_count += 1
            if any(keyword in fmt for keyword in rdf_keywords):
                rdf_count += 1
            if "JSON" in fmt:
                json_count += 1
            if "XLS" in fmt:
                xlsx_count += 1
            if "PDF" in fmt:
                pdf_count += 1

    return {
        "federalState": state,
        "baseEntryPoint": base_url,
        "visitedAt": str(date.today()),
        "datasetsInTotal": total,
        "dataSetsPerCategory": {
            "datasetsinGovermentAndPublic": gov_public,
            "datasetsinScience": science
        },
        "dataSetsPerFileExtensions": {
            "dataFileExtensionCSV": csv_count,
            "dataFileExtensionRDF": rdf_count,
            "dataFileExtensionJSON": json_count,
            "dataFileExtensionXLSX": xlsx_count,
            "dataFileExtensionPDF": pdf_count
        }
    }


# ---------------- MAIN ---------------- #

def main():

    os.makedirs("output", exist_ok=True)

    final_output = []

    for state, url in PORTALS.items():
        print(f"\nProcessing {state}...")
        stats = generate_statistics(state, url)
        final_output.append(stats)

    with open("output/germany_statistics.json", "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=4, ensure_ascii=False)

    print("\nDONE")


if __name__ == "__main__":
    main()