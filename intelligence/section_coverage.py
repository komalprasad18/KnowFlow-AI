import re


# =========================================================
# MULTI-PART QUESTION DETECTION
# =========================================================

SPLIT = re.compile(

    r"\b(?:and|also|plus)\s+"

    r"(?=(?:what|when|where|who|how|which|"
    r"can|do|does|should|must)\b)"

    r"|[?;]\s+",

    re.IGNORECASE
)


STOP = set(

    "what when where which does should would "
    "could must have need before after during "
    "about from with that this your their "
    "please company policy employee also "
    "then will".split()
)


# =========================================================
# KEYWORD EXTRACTION
# =========================================================

def terms(text):

    return {

        word.removesuffix("s")
        if len(word) > 4
        else word

        for word in re.findall(
            r"[a-z]{4,}",
            text.casefold()
        )

        if word not in STOP
    }


# =========================================================
# MULTI-SECTION EVIDENCE COVERAGE
# =========================================================

def cover_sections(
    question,
    analysis,
    ranked,
    eligible_chunks,
    top_k,
    role,
    access
):

    # Preserve existing comparison and period handling.

    if (

        not ranked

        or top_k < 3

        or analysis.get("intent") != "as_of"

    ):

        return ranked

    # Split independent question clauses.

    parts = SPLIT.split(question)

    if len(parts) < 2:

        return ranked

    # -----------------------------------------------------
    # RECHECK ACCESS PERMISSIONS
    # -----------------------------------------------------

    allowed = access.get_allowed_chunk_ids(
        role
    )

    policies = (
        analysis.get("policy_ids") or []
    )

    rows = [

        row

        for row in eligible_chunks

        if row["chunk_id"] in allowed

        and role in row.get(
            "allowed_roles",
            []
        )

        and row.get("chunk_type")
        != "revision_comparison"

        and (

            not policies

            or row["policy_id"] in policies
        )
    ]

    # -----------------------------------------------------
    # PRESERVE VERSION CONFLICT HANDLING
    # -----------------------------------------------------

    records = {}

    for row in rows:

        records.setdefault(

            row["policy_id"],

            set()

        ).add(
            row["record_id"]
        )

    if any(

        len(ids) > 1

        for ids in records.values()

    ):

        return ranked

    # -----------------------------------------------------
    # PREPARE ELIGIBLE DOCUMENT TERMS
    # -----------------------------------------------------

    tokens = {

        row["chunk_id"]: terms(
            row["text"]
        )

        for row in rows
    }

    result = list(ranked)

    # -----------------------------------------------------
    # CHECK SECONDARY QUESTION COVERAGE
    # -----------------------------------------------------

    for part in parts[1:3]:

        query = terms(part)

        if len(query) < 2:

            continue

        def score(row):

            document_terms = tokens.get(

                row["chunk_id"],

                set()
            )

            return len(

                query & document_terms
            )

        # Find strongest eligible lexical match.

        best = max(

            map(score, rows),

            default=0
        )

        # Require at least two matching terms
        # and at least 50% query-term coverage.

        if (

            best < 2

            or best * 2 < len(query)

        ):

            continue

        # Existing retrieval already covers this clause.

        if max(

            map(
                score,
                result[:top_k]
            )

        ) >= best:

            continue

        # Avoid promoting ambiguous matches.

        winners = [

            row

            for row in rows

            if score(row) == best
        ]

        if len(winners) != 1:

            continue

        winner = winners[0]

        key = winner["chunk_id"]

        # Preserve existing ranking metadata when available.

        existing = next(

            (

                row

                for row in result

                if row["chunk_id"] == key
            ),

            winner
        )

        # Remove duplicate occurrences.

        result = [

            row

            for row in result

            if row["chunk_id"] != key
        ]

        # Preserve the strongest two original results.

        result.insert(
            2,
            existing
        )

        # Promote at most one additional section.

        break

    return result