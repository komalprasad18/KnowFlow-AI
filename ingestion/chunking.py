import json
import re
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data" / "processed" / "pages.json"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "chunks.json"


def load_pages():

    with open(INPUT_PATH, encoding="utf-8") as file:
        return json.load(file)


def create_chunks(pages):

    chunks = []

    for page in pages:

        text = page["text"]

        # Remove document footer
        text = re.split(
            r"(?m)^Fictional organisation\.",
            text,
            maxsplit=1
        )[0].strip()

        # Detect policy section headings
        source_id = re.escape(page["source_document_id"])

        pattern = (
            rf"(?m)^[ \t]*{source_id}[ \t]+"
            rf"§[ \t]*(\d+\.\d+)[ \t]+([^\n]+)"
        )

        matches = list(re.finditer(pattern, text))

        expected_sections = [
            f"{page['page_number']}.{i}"
            for i in range(1, 4)
        ]

        detected_sections = [
            match.group(1) for match in matches
        ]

        if detected_sections != expected_sections:
            raise ValueError(
                f"Unexpected section structure in {page['page_id']}: "
                f"{detected_sections}"
            )

        # Preserve page-level context
        page_context = text[:matches[0].start()].strip()

        for i, match in enumerate(matches):

            start = match.start()

            end = (
                matches[i + 1].start()
                if i + 1 < len(matches)
                else len(text)
            )

            section_number = match.group(1)
            section_title = match.group(2).strip()

            chunk_text = text[start:end].strip()

            # Identify chunk type
            if page["source_type"] == "archive_summary":

                if section_number.endswith(".3"):
                    chunk_type = "revision_comparison"
                else:
                    chunk_type = "historical_provision"

            else:
                chunk_type = "active_provision"

            # Copy existing page metadata
            metadata = {
                key: value
                for key, value in page.items()
                if key != "text"
            }

            chunks.append({
                **metadata,
                "chunk_id": f"{page['record_id']}-s{section_number}",
                "section_number": section_number,
                "section_title": section_title,
                "chunk_type": chunk_type,
                "page_context": page_context,
                "word_count": len(chunk_text.split()),
                "text": chunk_text
            })

    return chunks


def save_chunks(chunks):

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:

        json.dump(
            chunks,
            file,
            indent=4,
            ensure_ascii=False
        )


if __name__ == "__main__":

    pages = load_pages()

    chunks = create_chunks(pages)

    save_chunks(chunks)

    print("=" * 60)
    print("KNOWFLOW AI - SECTION-AWARE CHUNKING")
    print("=" * 60)

    print("Total pages:", len(pages))
    print("Total chunks:", len(chunks))

    distribution = Counter(
        chunk["chunk_type"] for chunk in chunks
    )

    print("\nChunk distribution:")

    for chunk_type, count in distribution.items():
        print(chunk_type, ":", count)

    word_counts = [
        chunk["word_count"] for chunk in chunks
    ]

    print("\nChunk statistics:")
    print("Minimum words:", min(word_counts))
    print("Maximum words:", max(word_counts))
    print("Average words:", round(sum(word_counts) / len(word_counts), 2))

    print("\nSample chunk:")

    print(
        json.dumps(
            chunks[0],
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nOutput saved to:", OUTPUT_PATH)