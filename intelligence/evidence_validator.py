import calendar
import re
import unicodedata

from datetime import date
from decimal import Decimal


# =========================================================
# CONSTANTS
# =========================================================

INSUFFICIENT_EVIDENCE = (
    "Insufficient information in the retrieved policy documents."
)


MONTHS = (
    "jan feb mar apr may jun jul aug sep oct nov dec"
).split()


MONTH = (

    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|"
    r"Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)"
)


# =========================================================
# COMPLETE DATE PATTERN
# =========================================================

DATE = re.compile(

    rf"\b(?:"

    rf"\d{{4}}-\d{{2}}-\d{{2}}|"

    rf"\d{{1,2}} {MONTH},? \d{{4}}|"

    rf"{MONTH} \d{{1,2}},? \d{{4}}"

    rf")\b",

    re.IGNORECASE
)


# =========================================================
# MONTH AND YEAR PATTERN
# =========================================================

MONTH_YEAR = re.compile(

    rf"\b({MONTH})\s+((?:19|20)\d{{2}})\b",

    re.IGNORECASE
)


# =========================================================
# POLICY IDENTIFIERS AND VERSIONS
# =========================================================

LABEL = re.compile(

    r"\b(?:[A-Z]{2,10}-\d+|"
    r"v(?:ersion\s+)?\d+(?:\.\d+)*)\b",

    re.IGNORECASE
)


# =========================================================
# YEAR AND NUMBER PATTERNS
# =========================================================

YEAR = re.compile(
    r"\b(?:19|20)\d{2}\b"
)


NUMBER = re.compile(
    r"\d+(?:,\d{2,3})*(?:\.\d+)?"
)


# =========================================================
# CURRENCY AND MEASUREMENT PATTERNS
# =========================================================

CURRENCY = (

    r"(?:\b(?:INR|USD|EUR|GBP|Rs\.?|"
    r"rupees?|dollars?)|[₹$€£])"
)


UNITS = (

    r"(?:calendar |working |business |consecutive )*"

    r"(?:seconds?|minutes?|hours?|days?|weeks?|"

    r"months?|years?|percent|employees?|people|"

    r"users?|units?|times?|km|kilometres?)\b"
)


# =========================================================
# TEXT NORMALIZATION
# =========================================================

def normalize_text(text):

    text = unicodedata.normalize(
        "NFKC",
        str(text)
    )

    text = text.replace(
        "\u00ad",
        ""
    )

    text = text.translate(

        str.maketrans(

            "\u2018\u2019\u201c\u201d",

            "''\"\""
        )
    )

    return " ".join(
        text.split()
    )


# =========================================================
# NUMERICAL VALUE EXTRACTION
# =========================================================

def extract_numbers(text):

    matches = NUMBER.findall(
        text
    )

    return {

        Decimal(
            number.replace(",", "")
        )

        for number in matches
    }


# =========================================================
# COMPLETE DATE PARSING
# =========================================================

def parse_date(value):

    if "-" in value:

        return date.fromisoformat(
            value
        )

    first, second, year = (

        value.lower()

        .replace(",", "")

        .split()
    )

    if first.isdigit():

        day = first

        month = second

    else:

        month = first

        day = second

    month_number = MONTHS.index(
        month[:3]
    ) + 1

    return date(

        int(year),

        month_number,

        int(day)
    )


# =========================================================
# MONTH AND YEAR PARSING
# =========================================================

def month_span(match):

    month = MONTHS.index(

        match[1][:3].lower()

    ) + 1

    year = int(
        match[2]
    )

    start = date(

        year,

        month,

        1
    )

    end = date(

        year,

        month,

        calendar.monthrange(
            year,
            month
        )[1]
    )

    return start, end


# =========================================================
# DISTINGUISH YEARS FROM NUMERICAL QUANTITIES
# =========================================================

def is_year(text, match):

    left = text[:match.start()]

    right = text[match.end():]

    # Currency amounts must remain numerical quantities.

    if re.search(

        CURRENCY + r"\s*$|\d[.,]$",

        left,

        re.IGNORECASE

    ):

        return False

    # Measurements, percentages and decimal amounts.

    if re.match(

        rf"(?:[.,]\d|\s*-?\s*(?:%|{CURRENCY}|{UNITS}))",

        right,

        re.IGNORECASE

    ):

        return False

    # Temporal expressions.

    temporal_prefix = re.search(

        r"\b(?:in|during|throughout|for|year|"

        r"as of|by|from|since|until|through|"

        r"versus|vs) $",

        left,

        re.IGNORECASE
    )

    # Year used as an adjective.

    year_as_modifier = (

        re.search(

            r"(?:^|\bthe )$",

            left,

            re.IGNORECASE
        )

        and re.match(

            r" [a-z]",

            right,

            re.IGNORECASE
        )
    )

    # Parenthesized year.

    parenthesized_year = (

        left.endswith("(")

        and right.startswith(")")
    )

    # Possessive year.

    possessive_year = right.startswith(
        "'s "
    )

    return bool(

        temporal_prefix

        or year_as_modifier

        or parenthesized_year

        or possessive_year
    )


# =========================================================
# NUMERICAL AND TEMPORAL VALIDATION
# =========================================================

def check_numbers(
    text,
    quote,
    source,
    question
):

    # -----------------------------------------------------
    # 1. Read policy validity metadata
    # -----------------------------------------------------

    start = date.fromisoformat(
        source["valid_from"]
    )

    if source.get("valid_to"):

        end = date.fromisoformat(
            source["valid_to"]
        )

    else:

        end = date.max

    if end < start:

        return "invalid_metadata_or_date"

    # -----------------------------------------------------
    # 2. Validate policy identifiers and versions
    # -----------------------------------------------------

    labels = {

        source["policy_id"].lower(),

        "v" + str(
            source["version"]
        ).lower().removeprefix("v")
    }

    for token in LABEL.findall(text):

        normalized = (

            token.lower()

            .replace("version ", "v")
        )

        if normalized not in labels:

            return "wrong_policy_or_version"

    # Remove verified policy identifiers.

    text, quote, question = [

        LABEL.sub(" ", value)

        for value in (
            text,
            quote,
            question
        )
    ]

    # -----------------------------------------------------
    # 3. Validate complete dates
    # -----------------------------------------------------

    requested_dates = {

        parse_date(value)

        for value in DATE.findall(
            question
        )
    }

    for value in DATE.findall(text):

        claim_date = parse_date(
            value
        )

        if not start <= claim_date <= end:

            return "date_outside_policy"

        if (

            claim_date not in requested_dates

            and claim_date not in (
                start,
                end
            )

        ):

            return "unverified_date"

    # Remove validated complete dates.

    text, quote, question = [

        DATE.sub(" ", value)

        for value in (
            text,
            quote,
            question
        )
    ]

    # -----------------------------------------------------
    # 4. Validate month-and-year expressions
    # -----------------------------------------------------

    requested_months = {

        month_span(match)

        for match in MONTH_YEAR.finditer(
            question
        )
    }

    for match in MONTH_YEAR.finditer(text):

        first, last = month_span(
            match
        )

        # Prevent invented historical months.

        if (first, last) not in requested_months:

            return "unverified_date"

        # The policy must cover the entire claimed month.

        if first < start or last > end:

            return "date_outside_policy"

    # Remove verified month-and-year expressions.

    text, quote, question = [

        MONTH_YEAR.sub(" ", value)

        for value in (
            text,
            quote,
            question
        )
    ]

    # -----------------------------------------------------
    # 5. Validate standalone historical years
    # -----------------------------------------------------

    requested_years = {

        match[0]

        for match in YEAR.finditer(
            question
        )

        if is_year(
            question,
            match
        )
    }

    for match in YEAR.finditer(text):

        if not is_year(text, match):

            continue

        year = int(
            match[0]
        )

        if match[0] not in requested_years:

            return "unverified_year"

        if not start.year <= year <= end.year:

            return "unverified_year"

    # -----------------------------------------------------
    # 6. Extract factual numerical quantities
    # -----------------------------------------------------

    def quantities(value):

        cleaned = YEAR.sub(

            lambda match: (

                " "

                if is_year(value, match)

                else match[0]
            ),

            value
        )

        return extract_numbers(
            cleaned
        )

    # Remove policy section identifiers from evidence.

    quote = re.sub(

        r"§\s*\d+(?:\.\d+)*",

        " ",

        quote
    )

    # -----------------------------------------------------
    # 7. Strict numerical evidence validation
    # -----------------------------------------------------

    claim_numbers = quantities(
        text
    )

    evidence_numbers = quantities(
        quote
    )

    if not claim_numbers.issubset(
        evidence_numbers
    ):

        return "unsupported_number"

    return None


# =========================================================
# EVIDENCE VALIDATOR
# =========================================================

class EvidenceValidator:

    def __init__(self):

        self.last_reason = None


    def reject(self, reason):

        self.last_reason = reason

        return INSUFFICIENT_EVIDENCE


    def validate(
        self,
        response,
        sources,
        question=""
    ):

        self.last_reason = "verified"

        # -------------------------------------------------
        # 1. Validate response structure
        # -------------------------------------------------

        if not isinstance(response, dict):

            return self.reject(
                "invalid_response"
            )

        if response.get("status") != "answered":

            return self.reject(
                "invalid_status"
            )

        claims = response.get("claims")

        if not isinstance(claims, list) or not claims:

            return self.reject(
                "missing_claims"
            )

        source_map = {

            source["source_id"]: source

            for source in sources
        }

        validated_claims = []

        # -------------------------------------------------
        # 2. Validate generated claims
        # -------------------------------------------------

        for claim in claims:

            if not isinstance(claim, dict):

                return self.reject(
                    "invalid_claim"
                )

            if not isinstance(
                claim.get("text"),
                str
            ):

                return self.reject(
                    "invalid_claim_text"
                )

            claim_text = normalize_text(
                claim["text"]
            )

            if not claim_text:

                return self.reject(
                    "empty_claim"
                )

            # Prevent model-generated citation injection.

            if re.search(

                r"\[\s*S\d+",

                claim_text,

                re.IGNORECASE

            ):

                return self.reject(
                    "embedded_citation"
                )

            # ---------------------------------------------
            # 3. Validate evidence structure
            # ---------------------------------------------

            evidence = claim.get(
                "evidence"
            )

            if (

                not isinstance(evidence, list)

                or len(evidence) != 1

                or not isinstance(
                    evidence[0],
                    dict
                )

            ):

                return self.reject(
                    "one_passage_required"
                )

            item = evidence[0]

            source_id = item.get(
                "source_id"
            )

            quote = item.get(
                "quote"
            )

            if (

                not isinstance(source_id, str)

                or source_id not in source_map

                or not isinstance(quote, str)

            ):

                return self.reject(
                    "invalid_evidence"
                )

            source = source_map[
                source_id
            ]

            # ---------------------------------------------
            # 4. Verify original document passage
            # ---------------------------------------------

            quote = normalize_text(
                quote
            )

            source_text = normalize_text(
                source["text"]
            )

            if (

                len(quote.split()) < 4

                or quote not in source_text

            ):

                return self.reject(
                    "quote_mismatch"
                )

            # ---------------------------------------------
            # 5. Numerical and temporal validation
            # ---------------------------------------------

            try:

                reason = check_numbers(

                    claim_text,

                    quote,

                    source,

                    normalize_text(question)
                )

            except (

                KeyError,

                ValueError,

                TypeError,

                AttributeError,

                OverflowError

            ):

                return self.reject(
                    "invalid_metadata_or_date"
                )

            if reason:

                return self.reject(
                    reason
                )

            # ---------------------------------------------
            # 6. Application-controlled citations
            # ---------------------------------------------

            validated_claims.append(

                f"{claim_text} [{source_id}]"
            )

        # -------------------------------------------------
        # 7. Return validated answer
        # -------------------------------------------------

        return "\n\n".join(
            validated_claims
        )