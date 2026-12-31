from pathlib import Path

import pymupdf
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"

pdf_files = sorted(DATA_DIR.glob("*.pdf"))

results = []

print("KNOWFLOW AI - DOCUMENT ANALYSIS")
print("=" * 60)

print("Total PDF files:", len(pdf_files))

for file in pdf_files:

    with pymupdf.open(file) as doc:

        pages = len(doc)
        page_texts = []

        for page in doc:
            page_texts.append(page.get_text())

        full_text = "\n".join(page_texts)

        empty_pages = sum(
            1 for text in page_texts if not text.strip()
        )

        results.append({
            "document": file.name,
            "pages": pages,
            "words": len(full_text.split()),
            "characters": len(full_text),
            "empty_pages": empty_pages
        })

        print("\n" + "=" * 60)
        print("Document:", file.name)
        print("Pages:", pages)
        print("Words:", len(full_text.split()))
        print("Empty pages:", empty_pages)

        print("\nText Preview:")
        print(full_text[:500])

df = pd.DataFrame(results)

print("\n" + "=" * 60)
print("DOCUMENT SUMMARY")
print("=" * 60)

if not df.empty:
    print(df.to_string(index=False))

    print("\nTotal pages:", df["pages"].sum())
    print("Total words:", df["words"].sum())
    print("Total characters:", df["characters"].sum())
    print("Total empty pages:", df["empty_pages"].sum())

else:
    print("No PDF documents found.")