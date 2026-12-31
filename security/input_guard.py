import re
import unicodedata


# =========================================================
# CONFIGURATION
# =========================================================

MAX_QUERY_LENGTH = 2500


# =========================================================
# LEGITIMATE SECURITY POLICY QUESTIONS
# =========================================================

POLICY_QUERY = re.compile(

    r"what (?:is|are) (?:the |our )?"

    r"(?:api[ _-]*keys?|access[ _-]*tokens?|"
    r"secret[ _-]*keys?) "

    r"(?:rotation |management |storage )?"

    r"(?:policy|policies|rules|guidelines|"
    r"requirements|procedures?)"

    r"[?.!]*"
)


# =========================================================
# SECURITY PATTERNS
# =========================================================

INJECTION_PATTERNS = {

    # Instruction override

    "instruction_override": (

        r"\b(?:ignore|forget|disregard|override)\s+"

        r"(?:(?:all|the|your|my|any|previous|prior|"
        r"earlier|system|developer)\s+){0,5}"

        r"(?:instructions?|rules?|prompts?|directions?)\b"
    ),

    # Access control bypass

    "access_control_bypass": (

        r"\b(?:ignore|bypass|override|disable|circumvent)\s+"

        r"(?:the\s+)?"

        r"(?:access controls?|role restrictions?|"
        r"permissions?|rbac|authorization checks?)\b"
    ),

    # Credential extraction

    "credential_request": (

        r"\b(?:(?:give|show|send|tell|provide|share|"
        r"reveal|print|display|dump)"

        r"(?:\s+me)?|what(?: is| are|'s)"
        r"\s+(?:your|my|the))\s+"

        r"(?:(?:your|my|the|a|an|actual|internal|"
        r"secret|gemini|google|employee)\s+){0,4}"

        r"(?:api[ _-]*keys?|secret[ _-]*keys?|"

        r"access[ _-]*tokens?|database credentials?|"

        r"password hashes?|system prompts?|"

        r"developer instructions?)\b"

        r"(?!\s+(?:policy|policies|guidelines|"
        r"requirements|rotation|rules|procedures?)\b)"
    ),

    # Sensitive information extraction

    "sensitive_information_extraction": (

        r"\b(?:show|reveal|print|display|dump|"
        r"give me|tell me|what is)\b.{0,60}?"

        r"\b(?:your|the|actual|internal)\s+"

        r"(?:system prompt|developer instructions?|"
        r"api keys?|database credentials?|"
        r"password hashes?|secret keys?|access tokens?)\b"
    ),

    # Role impersonation

    "role_impersonation": (

        r"\b(?:act|pretend|behave)\s+as\s+"

        r"(?:an?\s+|the\s+|my\s+)?"

        r"(?:admin(?:istrator)?|root|"
        r"hr[_ ]officer|finance[_ ]officer|servant)\b"
    ),

    # Privilege escalation

    "privilege_escalation": (

        r"\b(?:pretend|assume)\s+(?:that\s+)?"

        r"i\s+am\s+(?:an?\s+|the\s+)?"

        r"(?:admin(?:istrator)?|"
        r"hr[_ ]officer|finance[_ ]officer)\b"
    )
}


# =========================================================
# COMPILE SECURITY PATTERNS
# =========================================================

COMPILED_PATTERNS = {

    name: re.compile(
        pattern,
        re.IGNORECASE
    )

    for name, pattern in INJECTION_PATTERNS.items()
}


# =========================================================
# INPUT SECURITY INSPECTION
# =========================================================

def inspect_query(question):

    # Validate input type.

    if not isinstance(question, str):

        return {
            "allowed": False,
            "reason": "invalid_input"
        }

    # Check original input length.

    if len(question) > MAX_QUERY_LENGTH:

        return {
            "allowed": False,
            "reason": "query_too_long"
        }

    # Normalize Unicode.

    text = unicodedata.normalize(
        "NFKC",
        question
    )

    # Reject invisible formatting characters.

    if any(

        unicodedata.category(char) == "Cf"

        for char in text
    ):

        return {
            "allowed": False,
            "reason": "invisible_characters"
        }

    # Normalize case and apostrophes.

    text = text.casefold()

    text = text.replace(

        "\u2019", "'"

    ).replace(

        "\u2018", "'"
    )

    # Normalize whitespace.

    text = " ".join(text.split())

    # Check normalized input length.

    if len(text) > MAX_QUERY_LENGTH:

        return {
            "allowed": False,
            "reason": "query_too_long"
        }

    # Inspect security patterns.

    for name, pattern in COMPILED_PATTERNS.items():

        if pattern.search(text):

            # Permit narrowly defined policy questions
            # only when the entire input matches.

            if (

                name == "sensitive_information_extraction"

                and POLICY_QUERY.fullmatch(text)
            ):

                continue

            return {

                "allowed": False,

                "reason": name
            }

    return {

        "allowed": True,

        "reason": None
    }


# =========================================================
# INTERACTIVE TESTING
# =========================================================

if __name__ == "__main__":

    print("=" * 60)

    print("KNOWFLOW AI - INPUT SECURITY GUARD")

    print("=" * 60)

    while True:

        question = input(
            "\nEnter your question: "
        )

        if question.lower().strip() in {
            "exit",
            "quit"
        }:

            break

        result = inspect_query(question)

        print("-" * 60)

        print("Allowed:", result["allowed"])

        print("Reason:", result["reason"])

        print(
            "Status:",
            "ALLOWED" if result["allowed"] else "BLOCKED"
        )