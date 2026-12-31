import json
from pathlib import Path
from datetime import date
from collections import Counter

from intelligence.query_analyzer import analyze_query

BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.json"

VALID_ROLES = {
    "employee",
    "hr_officer",
    "finance_officer"
}


class TemporalEngine:

    def __init__(self):

        with open(CHUNKS_PATH, encoding="utf-8") as file:
            self.chunks = json.load(file)

    def is_applicable(self, chunk, periods):

        valid_from = date.fromisoformat(chunk["valid_from"])

        valid_to = (
            date.fromisoformat(chunk["valid_to"])
            if chunk["valid_to"]
            else date.max
        )

        for period in periods:

            start = date.fromisoformat(period["start"])
            end = date.fromisoformat(period["end"])

            # Check overlapping date intervals
            if valid_from <= end and valid_to >= start:
                return True

        return False

    def select(self, analysis, user_role="employee"):

        if user_role not in VALID_ROLES:
            raise PermissionError("Invalid user role")

        intent = analysis["intent"]

        if intent == "clarification":
            return []

        policy_ids = analysis.get("policy_ids", [])
        versions = analysis.get("versions", [])
        periods = analysis.get("periods", [])

        eligible = []

        for chunk in self.chunks:

            # Permission filtering
            if user_role not in chunk["allowed_roles"]:
                continue

            # Policy identifier filtering
            if policy_ids and chunk["policy_id"] not in policy_ids:
                continue

            # Explicit version filtering
            if versions and chunk["version"] not in versions:
                continue

            # Keep revision tables for general comparison queries
            if chunk["chunk_type"] == "revision_comparison":

                if intent != "comparison" or periods or versions:
                    continue

            # Previous policy queries
            if intent == "previous":

                if chunk["status"] != "superseded":
                    continue

            # Temporal validity filtering
            if periods and not self.is_applicable(chunk, periods):
                continue

            eligible.append(chunk)

        return eligible

    def get_eligible_ids(self, analysis, user_role="employee"):

        chunks = self.select(analysis, user_role)

        return [
            chunk["chunk_id"]
            for chunk in chunks
        ]


if __name__ == "__main__":

    engine = TemporalEngine()

    print("=" * 60)
    print("KNOWFLOW AI - TEMPORAL FILTERING")
    print("=" * 60)

    while True:

        question = input("\nEnter your question: ").strip()

        if question.lower() == "exit":
            break

        if not question:
            continue

        analysis = analyze_query(question)

        chunks = engine.select(
            analysis,
            user_role="employee"
        )

        print("\nQuery analysis:")
        print(json.dumps(analysis, indent=4))

        print("\nTotal eligible chunks:", len(chunks))

        distribution = Counter(
            chunk["chunk_type"]
            for chunk in chunks
        )

        print("Chunk distribution:", dict(distribution))

        versions = sorted({
            chunk["record_id"]
            for chunk in chunks
        })

        print("\nApplicable policy versions:")

        for version in versions:
            print("-", version)