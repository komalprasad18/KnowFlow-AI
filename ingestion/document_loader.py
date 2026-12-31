import csv
import json
from pathlib import Path

import pymupdf

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data" / "raw"
METADATA_PATH = BASE_DIR / "data" / "metadata" / "policy_metadata.csv"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "pages.json"


def load_documents():

    documents = []

    with open(METADATA_PATH, encoding="utf-8-sig") as file:
        records = list(csv.DictReader(file))

    for record in records:

        pdf_path = DATA_DIR / record["source_file"]

        with pymupdf.open(pdf_path) as pdf:

            start = int(record["page_start"])
            end = int(record["page_end"])

            for page_number in range(start, end + 1):

                page = pdf[page_number - 1]

                text = page.get_text().strip()

                if not text:
                    continue

                documents.append({
                    "page_id": f"{record['record_id']}-p{page_number}",
                    "record_id": record["record_id"],
                    "policy_id": record["policy_id"],
                    "version": record["version"],
                    "category": record["category"],
                    "source_file": record["source_file"],
                    "source_document_id": record["source_document_id"],
                    "page_number": page_number,
                    "valid_from": record["valid_from"],
                    "valid_to": record["valid_to"] or None,
                    "status": record["status"],
                    "source_type": record["source_type"],
                    "allowed_roles": record["allowed_roles"].split("|"),
                    "text": text
                })

    return documents


def save_documents(documents):

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(
            documents,
            file,
            indent=4,
            ensure_ascii=False
        )


if __name__ == "__main__":

    documents = load_documents()

    save_documents(documents)

    print("=" * 60)
    print("KNOWFLOW AI - DOCUMENT INGESTION")
    print("=" * 60)

    print("Total pages ingested:", len(documents))

    for doc in documents:
        print(
            doc["page_id"],
            "|",
            doc["status"],
            "|",
            len(doc["text"].split()),
            "words"
        )

    print("\nOutput saved to:", OUTPUT_PATH)