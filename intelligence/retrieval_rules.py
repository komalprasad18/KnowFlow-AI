import re

from datetime import date, timedelta

from intelligence.query_analyzer import (
    analyze_query as parse
)

from intelligence.section_coverage import (
    cover_sections as original
)


# =========================================================
# TEMPORAL QUERY INTERPRETATION
# =========================================================

def analyze_query(question, reference_date=None):

    today = reference_date or date.today()

    analysis = parse(question, today)

    periods = analysis["periods"]

    if (
        analysis["intent"] != "comparison"
        or len(periods) != 1
        or analysis["versions"]
    ):
        return analysis

    text = " ".join(
        question.lower().split()
    )

    current = periods[0]

    start = date.fromisoformat(
        current["start"]
    )

    # Comparisons beginning at a historical date.

    if (
        re.search(r"\bsince\b", text)
        and start <= today
    ):

        current["end"] = today.isoformat()

    # Comparisons across an effective date.

    elif (
        current["start"] == current["end"]
        and re.search(
            r"\bbefore and after\b",
            text
        )
    ):

        previous = (
            start - timedelta(days=1)
        ).isoformat()

        periods.insert(
            0,
            {
                "start": previous,
                "end": previous
            }
        )

    return analysis


# =========================================================
# NUMERICAL RANGE INTERPRETATION
# =========================================================

N = (
    r"(?:\d{1,3}(?:,\d{2})*,\d{3}|"
    r"\d{1,3}(?:,\d{3})+|\d+)"
)


MONEY = re.compile(

    rf"(?:\bINR\s*|₹\s*)({N})(?!\w|[.,]\d)",

    re.IGNORECASE
)


BAND = re.compile(

    rf"^(?:(Up to|Above) )?"
    rf"(?:INR )?({N})"
    rf"(?: *[-–] *(?:INR )?({N}))?[ \t]*$",

    re.IGNORECASE | re.MULTILINE
)


def band(text, amount):

    found = []

    for match in BAND.finditer(text):

        operator, low, high = match.groups()

        lower = int(
            low.replace(",", "")
        )

        if operator and not high:

            if operator.lower() == "up to":

                applicable = amount <= lower

            else:

                applicable = amount > lower

        elif high and not operator:

            upper = int(
                high.replace(",", "")
            )

            applicable = (
                lower <= amount <= upper
            )

        else:

            continue

        if applicable:

            found.append(
                match[0].strip()
            )

    # Avoid ambiguous numerical ranges.

    if len(found) == 1:

        return found[0]

    return None


# =========================================================
# QUERY TERM NORMALIZATION
# =========================================================

def terms(text):

    text = re.sub(

        r"\b(?:above|exceed\w*|over)\b",

        "exceed",

        text.lower()
    )

    text = re.sub(

        r"\barrangements?\b",

        "arrange",

        text
    )

    skip = set(

        "what whose should would where when "
        "which before after need make must have "
        "that".split()
    )

    return {

        word.removesuffix("s")

        for word in re.findall(
            r"[a-z]{4,}",
            text
        )

        if word not in skip
    }


# =========================================================
# MULTI-SECTION RETRIEVAL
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

    if (
        not ranked
        or analysis["intent"] not in (
            "as_of",
            "period"
        )
    ):

        return ranked

    # -----------------------------------------------------
    # Recheck database permissions
    # -----------------------------------------------------

    allowed = access.get_allowed_chunk_ids(
        role
    )

    rows = [

        row

        for row in eligible_chunks

        if row["chunk_id"] in allowed

        and role in row["allowed_roles"]

        and row["chunk_type"]
        != "revision_comparison"

        and (
            not analysis["policy_ids"]
            or row["policy_id"] in analysis["policy_ids"]
        )
    ]

    # Preserve existing conflict resolution.

    records = {
        row["record_id"]
        for row in rows
    }

    policies = {
        row["policy_id"]
        for row in rows
    }

    if len(records) != len(policies):

        return ranked

    # -----------------------------------------------------
    # Promote eligible evidence without duplication
    # -----------------------------------------------------

    def promote(row, position):

        key = row["chunk_id"]

        existing = next(

            (
                item for item in ranked
                if item["chunk_id"] == key
            ),

            row
        )

        result = [

            item for item in ranked

            if item["chunk_id"] != key
        ]

        result.insert(
            position,
            existing
        )

        return result

    # -----------------------------------------------------
    # Authorized numerical table matching
    # -----------------------------------------------------

    amounts = MONEY.findall(question)

    if (

        len(amounts) == 1

        and re.search(

            r"\b(?:purchases?|procurement|"
            r"quotations?|quotes?)\b",

            question,

            re.IGNORECASE
        )
    ):

        amount = int(
            amounts[0].replace(",", "")
        )

        matches = []

        for row in rows:

            if re.search(

                r"\b(?:purchase|procurement)\b",

                row["section_title"],

                re.IGNORECASE
            ):

                label = band(
                    row["text"],
                    amount
                )

                if label:

                    matches.append(
                        (row, label)
                    )

        if len(matches) == 1:

            row, label = matches[0]

            analysis["applicable_purchase_range"] = label

            ranked = promote(row, 0)

    # -----------------------------------------------------
    # Detect independent question clauses
    # -----------------------------------------------------

    if top_k >= 3:

        parts = re.split(

            r"\b(?:and|also|plus)\s+"

            r"(?=(?:what|whose|who|how|where|"
            r"when|which|can|do|am|should|must)\b)"

            r"|[?;]\s+",

            question,

            flags=re.IGNORECASE
        )

        for part in parts[1:3]:

            query = terms(part)

            # Preserve relevant context across clauses.

            if (

                "exceed" in query

                and terms(question) & {
                    "cap",
                    "limit"
                }
            ):

                query.add("cap")

            if len(query) < 2:

                continue

            def score(row):

                return len(

                    query & terms(
                        row["text"]
                    )
                )

            best = max(

                map(score, rows),

                default=0
            )

            if (

                best >= 2

                and best * 2 >= len(query)

            ):

                winners = [

                    row

                    for row in rows

                    if score(row) == best
                ]

                if len(winners) == 1:

                    existing_ids = {

                        row["chunk_id"]

                        for row in ranked[:top_k]
                    }

                    if (

                        winners[0]["chunk_id"]

                        not in existing_ids

                    ):

                        return promote(
                            winners[0],
                            2
                        )

                    return ranked

    # Preserve existing coverage logic.

    return original(

        question,

        analysis,

        ranked,

        rows,

        top_k,

        role,

        access
    )