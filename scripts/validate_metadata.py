import csv
from pathlib import Path
from datetime import date
from collections import defaultdict

import pymupdf

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data" / "raw"
METADATA_PATH = BASE_DIR / "data" / "metadata" / "policy_metadata.csv"

VALID_ROLES = {"employee", "hr_officer", "finance_officer"}
VALID_STATUSES = {"active", "superseded"}

errors = []
record_ids = set()
policy_versions = defaultdict(list)

with open(METADATA_PATH, encoding="utf-8-sig") as file:
    records = list(csv.DictReader(file))

print("=" * 60)
print("KNOWFLOW AI - METADATA VALIDATION")
print("=" * 60)

for record in records:

    record_id = record["record_id"]

    try:
        # Validate unique record ID
        if record_id in record_ids:
            errors.append(f"{record_id}: Duplicate record ID")

        record_ids.add(record_id)

        # Validate record ID format
        expected_id = f"{record['policy_id']}-v{record['version']}"

        if record_id != expected_id:
            errors.append(f"{record_id}: Invalid record ID format")

        # Validate source file
        pdf_path = DATA_DIR / record["source_file"]

        if not pdf_path.is_file():
            errors.append(f"{record_id}: PDF file not found")
        else:
            # Validate page range
            with pymupdf.open(pdf_path) as doc:

                start = int(record["page_start"])
                end = int(record["page_end"])

                if not 1 <= start <= end <= len(doc):
                    errors.append(f"{record_id}: Invalid page range")

        # Validate effective dates
        valid_from = date.fromisoformat(record["valid_from"])

        valid_to = (
            date.fromisoformat(record["valid_to"])
            if record["valid_to"]
            else date.max
        )

        if valid_from > valid_to:
            errors.append(f"{record_id}: Invalid date interval")

        # Validate status
        if record["status"] not in VALID_STATUSES:
            errors.append(f"{record_id}: Invalid policy status")

        # Validate roles
        roles = set(record["allowed_roles"].split("|"))

        if not roles.issubset(VALID_ROLES):
            errors.append(f"{record_id}: Invalid user roles")

        policy_versions[record["policy_id"]].append(
            (valid_from, valid_to, record_id)
        )

    except (ValueError, KeyError, OSError, RuntimeError) as e:
        errors.append(f"{record_id}: {e}")

# Check overlapping policy versions
for policy_id, versions in policy_versions.items():

    versions.sort()

    for i in range(1, len(versions)):
        previous = versions[i - 1]
        current = versions[i]

        if current[0] <= previous[1]:
            errors.append(
                f"{policy_id}: Overlapping effective dates "
                f"between {previous[2]} and {current[2]}"
            )

# Display validation results
print("Total metadata records:", len(records))
print("Unique policy IDs:", len(policy_versions))
print("Unique record IDs:", len(record_ids))
print("Total validation errors:", len(errors))

print("-" * 60)

if not records:
    print("VALIDATION FAILED: No metadata records found")

elif errors:
    print("VALIDATION FAILED")

    for error in errors:
        print("-", error)

else:
    print("VALIDATION PASSED")
    print("All metadata records are valid.")