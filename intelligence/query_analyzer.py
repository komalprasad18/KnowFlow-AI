import calendar
import re

from datetime import date, timedelta


# =========================================================
# DATE CONFIGURATION
# =========================================================

MONTHS = {
    name.lower(): index
    for index, name in enumerate(calendar.month_name)
    if name
}

MONTH_PATTERN = "|".join(MONTHS)

DATE_PATTERN = re.compile(
    rf"\b(?:"
    rf"20\d{{2}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}/\d{{1,2}}/20\d{{2}}|"
    rf"(?:\d{{1,2}}\s+)?"
    rf"(?:{MONTH_PATTERN})\s+20\d{{2}}|"
    rf"20\d{{2}}"
    rf")\b",
    re.IGNORECASE
)


# =========================================================
# CREATE DATE PERIOD
# =========================================================

def period(start, end):

    return {
        "start": start.isoformat(),
        "end": end.isoformat()
    }


# =========================================================
# EXTRACT DATES AND PERIODS
# =========================================================

def extract_periods(question):

    results = []

    text = question.lower()

    for match in DATE_PATTERN.finditer(text):

        value = match[0]

        # Avoid interpreting monetary amounts as years.

        if len(value) == 4 and re.search(
            r"(?:\binr|₹|\brs\.?)\s*$",
            text[:match.start()]
        ):
            continue

        parts = value.split()

        # ISO date

        if "-" in value:

            start = end = date.fromisoformat(value)

        # DD/MM/YYYY

        elif "/" in value:

            day, month, year = map(
                int,
                value.split("/")
            )

            start = end = date(
                year,
                month,
                day
            )

        # Full date

        elif len(parts) == 3:

            day, month, year = parts

            start = end = date(
                int(year),
                MONTHS[month],
                int(day)
            )

        # Month and year

        elif len(parts) == 2:

            month = MONTHS[parts[0]]

            year = int(parts[1])

            start = date(year, month, 1)

            end = date(
                year,
                month,
                calendar.monthrange(year, month)[1]
            )

        # Complete year

        else:

            year = int(value)

            start = date(year, 1, 1)

            end = date(year, 12, 31)

        item = period(start, end)

        if item not in results:

            results.append(item)

    return results


# =========================================================
# QUERY ANALYZER
# =========================================================

def analyze_query(question, reference_date=None):

    today = reference_date or date.today()

    text = " ".join(
        question.lower().split()
    )

    # Extract policy identifiers.

    policy_ids = re.findall(
        r"\b(?:HR|FIN|IT|OPS)-\d{3}\b",
        text.upper()
    )

    # Support v2.0 and version 2.0.

    versions = re.findall(
        r"\bv(?:ersion\s+)?(\d+(?:\.\d+)*)\b",
        text
    )

    result = {
        "question": question,
        "policy_ids": list(dict.fromkeys(policy_ids)),
        "versions": list(dict.fromkeys(versions)),
        "periods": [],
        "intent": "clarification"
    }

    # -----------------------------------------------------
    # Extract requested dates.
    # -----------------------------------------------------

    try:

        periods = extract_periods(text)

    except ValueError:

        result["message"] = (
            "Please provide a valid policy date."
        )

        return result

    # -----------------------------------------------------
    # Detect natural language comparison intent.
    # -----------------------------------------------------

    change = re.search(
        r"\b(?:how|what|when)\s+"
        r"(?:did|has|have|had|does|do|will)\b"
        r"(?!\s+(?:i|we|you)\b)"
        r".{0,160}?"
        r"\b(?:change|changed|differ|"
        r"increase|decrease)\b",
        text
    )

    compare = change or re.search(
        r"\b(compare|comparison|changed|changes|"
        r"revision|evolution|difference|differences|"
        r"versus|vs|differ|increased|decreased)\b",
        text
    )

    # -----------------------------------------------------
    # Comparison queries
    # -----------------------------------------------------

    if compare:

        result["intent"] = "comparison"

        transition_query = re.search(
            r"\b(change|changed|increase|decrease|"
            r"increased|decreased)\s+"
            r"(on|from|effective)\b",
            text
        )

        # A transition on a particular date requires
        # evidence from both sides of the transition.

        if (
            len(periods) == 1
            and not versions
            and periods[0]["start"] == periods[0]["end"]
            and transition_query
        ):

            effective_date = date.fromisoformat(
                periods[0]["start"]
            )

            previous_date = (
                effective_date - timedelta(days=1)
            )

            periods.insert(
                0,
                period(previous_date, previous_date)
            )

    # -----------------------------------------------------
    # Ambiguous multiple dates
    # -----------------------------------------------------

    elif len(periods) > 1:

        result["intent"] = "clarification"

        result["message"] = (
            "Please specify which dates to compare."
        )

    # -----------------------------------------------------
    # Specific date or period
    # -----------------------------------------------------

    elif periods:

        if periods[0]["start"] == periods[0]["end"]:

            result["intent"] = "as_of"

        else:

            result["intent"] = "period"

    # -----------------------------------------------------
    # Explicit policy version
    # -----------------------------------------------------

    elif versions:

        result["intent"] = "version"

    # -----------------------------------------------------
    # Previous policy
    # -----------------------------------------------------

    elif re.search(
        r"\b(previous|old|historical|superseded|prior)"
        r"\s+(policy|version|rules)\b",
        text
    ):

        result["intent"] = "previous"

    # -----------------------------------------------------
    # Relative historical period
    # -----------------------------------------------------

    elif "last year" in text:

        year = today.year - 1

        periods = [
            period(
                date(year, 1, 1),
                date(year, 12, 31)
            )
        ]

        result["intent"] = "period"

    # -----------------------------------------------------
    # Default to current policy
    # -----------------------------------------------------

    else:

        if "yesterday" in text:

            selected_date = (
                today - timedelta(days=1)
            )

        else:

            selected_date = today

        periods = [
            period(selected_date, selected_date)
        ]

        result["intent"] = "as_of"

    result["periods"] = periods

    return result


# =========================================================
# INTERACTIVE TESTING
# =========================================================

if __name__ == "__main__":

    import json

    print("=" * 65)
    print("KNOWFLOW AI - QUERY ANALYZER")
    print("=" * 65)

    while True:

        question = input(
            "\nEnter your question: "
        ).strip()

        if question.lower() in {"exit", "quit"}:

            break

        if not question:

            continue

        result = analyze_query(question)

        print(
            json.dumps(
                result,
                indent=4
            )
        )