from datetime import date
from itertools import combinations


class ConflictEngine:

    def get_interval(self, chunk):

        start = date.fromisoformat(chunk["valid_from"])

        end = (
            date.fromisoformat(chunk["valid_to"])
            if chunk["valid_to"]
            else date.max
        )

        return start, end

    def find_overlaps(self, records, periods):

        conflicts = []

        for first, second in combinations(records, 2):

            if first["policy_id"] != second["policy_id"]:
                continue

            if first["record_id"] == second["record_id"]:
                continue

            start1, end1 = self.get_interval(first)
            start2, end2 = self.get_interval(second)

            overlap_start = max(start1, start2)
            overlap_end = min(end1, end2)

            if overlap_start > overlap_end:
                continue

            # Check whether the overlap affects the requested period
            if periods:

                applicable = any(
                    overlap_start <= date.fromisoformat(p["end"])
                    and overlap_end >= date.fromisoformat(p["start"])
                    for p in periods
                )

                if not applicable:
                    continue

            conflicts.append({
                "policy_id": first["policy_id"],
                "record_1": first["record_id"],
                "record_2": second["record_id"],
                "overlap_start": overlap_start.isoformat(),
                "overlap_end": overlap_end.isoformat()
            })

        return conflicts

    def resolve(
        self,
        analysis,
        candidates,
        eligible_chunks,
        top_k=5
    ):

        eligible_map = {
            chunk["chunk_id"]: chunk
            for chunk in eligible_chunks
        }

        ranked = []
        seen = set()

        # Recheck candidate eligibility and deduplicate
        for chunk in candidates:

            chunk_id = chunk["chunk_id"]

            if chunk_id not in eligible_map:
                continue

            if chunk_id in seen:
                continue

            # Use canonical metadata
            ranked.append({
                **chunk,
                **eligible_map[chunk_id]
            })

            seen.add(chunk_id)

        if not ranked:

            return {
                "status": "insufficient_evidence",
                "conflicts": [],
                "missing_records": [],
                "chunks": []
            }

        # Identify policy groups relevant to the query
        policy_ids = analysis.get("policy_ids", [])

        if not policy_ids:
            policy_ids = [ranked[0]["policy_id"]]

        records = {}

        for chunk in eligible_chunks:

            if chunk["policy_id"] not in policy_ids:
                continue

            if chunk["chunk_type"] == "revision_comparison":
                continue

            records[chunk["record_id"]] = chunk

        # Detect overlapping policy versions
        conflicts = self.find_overlaps(
            list(records.values()),
            analysis.get("periods", [])
        )

        if conflicts:

            return {
                "status": "unresolved_overlap",
                "conflicts": conflicts,
                "missing_records": [],
                "chunks": []
            }

        # Ensure coverage of applicable versions
        required_ids = set()
        missing_records = []

        for policy_id in policy_ids:

            policy_records = [
                record_id
                for record_id, record in records.items()
                if record["policy_id"] == policy_id
            ]

            # Multiple applicable versions require separate evidence
            if len(policy_records) > 1:

                for record_id in policy_records:

                    matching = next(
                        (
                            chunk for chunk in ranked
                            if chunk["record_id"] == record_id
                            and chunk["chunk_type"]
                            != "revision_comparison"
                        ),
                        None
                    )

                    if matching:
                        required_ids.add(matching["chunk_id"])
                    else:
                        missing_records.append(record_id)

        if missing_records or len(required_ids) > top_k:

            return {
                "status": "coverage_gap",
                "conflicts": [],
                "missing_records": missing_records,
                "chunks": ranked[:top_k]
            }

        # Reserve space for evidence from each required version
        selected_ids = set(required_ids)

        for chunk in ranked:

            if len(selected_ids) >= top_k:
                break

            selected_ids.add(chunk["chunk_id"])

        selected = [
            chunk for chunk in ranked
            if chunk["chunk_id"] in selected_ids
        ]

        return {
            "status": (
                "version_change"
                if required_ids
                else "consistent"
            ),
            "conflicts": [],
            "missing_records": [],
            "chunks": selected
        }