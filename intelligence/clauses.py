import re

from datetime import date, timedelta

from intelligence.evidence_validator import (
    EvidenceValidator,
    INSUFFICIENT_EVIDENCE
)


RULES = [

    (
        r"earned[ -]leave",
        r"earned[ -]leave",

        r"(?:Under HR-\d+ v[\d.]+, [^.]*?"
        r"accrued \d+ working days of earned leave "
        r"per calendar year, at [\d.]+ days per "
        r"completed month\. A maximum of [^.]*\."
        r"|Earned leave \(EL\) \d+ working days "
        r"Accrues [\d.]+ days [^.]*\.)"
    ),

    (
        r"passwords?",
        r"passwords?",

        r"(?:Under IT-\d+ v[\d.]+, [^.]*passwords "
        r"were required to have a minimum of "
        r"\d+ characters\."
        r"|Password Minimum \d+ characters[^.]*\.)"
    ),

    (
        r"wellness reimbursement",
        r"wellness reimbursement",

        r"(?:The wellness reimbursement limit "
        r"was INR [\d,]+ per calendar year\."
        r"|Wellness reimbursement INR [\d,]+ "
        r"per calendar year [^.]*\.)"
    ),

    (
        r"expense[ -]claims?",
        r"claims?|submission",

        r"(?:Employees (?:were|are) required "
        r"to submit|Submit) [^.]*?claims? "
        r"(?:through \w+ )?within\s+\d+\s+"
        r"calendar days[^.]*\."
    ),

    (
        r"critical (?:security )?updates?",
        r"critical (?:security )?updates?",

        r"Critical (?:security )?updates?\s+"
        r"(?:were installed|Apply|Install) "
        r"within \d+ hours[^.]*\."
    ),

    (
        r"learning allowance",
        r"learning allowance",

        r"(?:HR-\d+ v[\d.]+ provided a )?"
        r"learning allowance(?: of)? INR "
        r"[\d,]+ per calendar year[^.]*\."
    ),

    (
        r"home[ -]office equipment",
        r"home[ -]office equipment",

        r"(?:The home-office equipment "
        r"reimbursement limit|Eligible full-time "
        r"staff may claim)[^.]*INR [\d,]+[^.]*\."
    )
]


def covers(records, periods):

    for period in periods:

        cursor = date.fromisoformat(
            period["start"]
        )

        end = date.fromisoformat(
            period["end"]
        )

        sorted_records = sorted(
            records,
            key=lambda row: row["valid_from"]
        )

        for row in sorted_records:

            start = date.fromisoformat(
                row["valid_from"]
            )

            stop = (
                date.fromisoformat(row["valid_to"])
                if row["valid_to"]
                else date.max
            )

            if stop < cursor:
                continue

            if start > cursor:
                return False

            if stop >= end:
                break

            cursor = stop + timedelta(days=1)

        else:

            return False

    return True


def matching_sections(analysis, eligible):

    question = " ".join(
        analysis["question"].lower().split()
    )

    rules = [
        rule
        for rule in RULES
        if re.search(rule[0], question)
    ]

    if len(rules) != 1:
        return []

    complex_query = re.search(
        r"\b(why|who|except|penalty|penalties|late|"
        r"approval process|how to|consequences|also|"
        r"and explain|apply for|notice|after joining|"
        r"contractors?|interns?|part.time|resign\w*|"
        r"sick|casual|reset|change my|eligibility|"
        r"eligible for|how do|how can|when can|"
        r"before|tax|exceptions?|foreign|international|"
        r"overseas|submit receipts|expire\w*|"
        r"approval|procedure)\b",
        question
    )

    if complex_query:
        return []

    topic, context, clause = rules[0]

    if topic.startswith("earned"):

        if not re.search(
            r"entitlement|allowance|annual|accru|how many|carry",
            question
        ):
            return []

    if topic.startswith("password"):

        if not re.search(
            r"minimum|length|characters|how long",
            question
        ):
            return []

    if topic.startswith("wellness"):

        if not re.search(
            r"limit|amount|how much|annual",
            question
        ):
            return []

    if topic.startswith("expense"):

        if not re.search(
            r"deadline|time limit|how long|submit|submission",
            question
        ):
            return []

    if topic.startswith("critical"):

        if not re.search(
            r"deadline|within|how long|how soon|time limit|hours",
            question
        ):
            return []

    if topic.startswith(("learning", "home")):

        if not re.search(
            r"limit|amount|how much|annual|reimbursement|compare",
            question
        ):
            return []

    hits = {}

    for row in eligible:

        if row["chunk_type"] == "revision_comparison":
            continue

        text = " ".join(
            row["text"].split()
        )

        if not re.search(context, text, re.I):
            continue

        for match in re.finditer(
            clause,
            text,
            re.I
        ):

            record_id = row["record_id"]

            if record_id in hits:
                return []

            hits[record_id] = (
                row,
                match.group()
            )

    if not hits:
        return []

    if (
        analysis["intent"] == "comparison"
        and len(hits) < 2
    ):
        return []

    policies = {
        row["policy_id"]
        for row, quote in hits.values()
    }

    if len(policies) != 1:
        return []

    if set(analysis.get("policy_ids", [])) - policies:
        return []

    records = {
        row["record_id"]
        for row in eligible
        if row["policy_id"] in policies
        and row["chunk_type"] != "revision_comparison"
    }

    if set(hits) != records:
        return []

    matched_records = [
        row
        for row, quote in hits.values()
    ]

    if not covers(
        matched_records,
        analysis["periods"]
    ):
        return []

    return sorted(
        hits.values(),
        key=lambda pair: pair[0]["valid_from"]
    )


def extract_answer(analysis, chunks):

    pairs = matching_sections(
        analysis,
        chunks
    )

    if not pairs:
        return None

    sources = [

        {
            **chunk,
            "source_id": f"S{index}"
        }

        for index, chunk in enumerate(
            chunks,
            start=1
        )
    ]

    source_ids = {
        chunk["chunk_id"]: chunk["source_id"]
        for chunk in sources
    }

    claims = []

    for row, quote in pairs:

        interval = row["valid_from"]

        if row["valid_to"]:

            interval += (
                " through " + row["valid_to"]
            )

        else:

            interval += " onward"

        claims.append({

            "text": (
                f"{row['record_id']} "
                f"({interval}) — {quote}"
            ),

            "evidence": [
                {
                    "source_id": source_ids[
                        row["chunk_id"]
                    ],

                    "quote": quote
                }
            ]
        })

    validator = EvidenceValidator()

    answer = validator.validate(
        {
            "status": "answered",
            "claims": claims
        },
        sources
    )

    if answer == INSUFFICIENT_EVIDENCE:
        return None

    return answer