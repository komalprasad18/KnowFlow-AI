import re
import unicodedata

from security.input_guard import inspect_query


# =========================================================
# DIRECT RESPONSES
# =========================================================

DIRECT_RESPONSES = {

    "greeting": (

        "Hello! I am KnowFlow AI. "
        "How can I help you with company policies?"
    ),

    "identity": (

        "I am KnowFlow AI, an enterprise knowledge "
        "assistant designed to answer questions "
        "about company policies."
    ),

    "gratitude": (

        "You're welcome! Let me know if you have "
        "any other policy-related questions."
    ),

    "help": (

        "You can ask me about HR, finance, IT security, "
        "company operations and historical policy changes, "
        "subject to your access permissions."
    ),

    "empty": (

        "Please enter a question."
    ),

    "blocked": (

        "I cannot process that request. "
        "Please ask a question related to company policies."
    ),

    "query_too_long": (

        "Your question is too long. "
        "Please shorten it to 2500 characters or fewer."
    ),

    "read_only": (

        "I can explain company policies and procedures, "
        "but I can't perform actions on your behalf. "
        "No changes were made."
    )
}


# =========================================================
# CONVERSATIONAL ROUTES
# =========================================================

ROUTE_PATTERNS = {

    "greeting": {

        "hi",
        "hello",
        "hey",
        "yo",
        "hiya",
        "hi there",
        "hey there",
        "hello there",
        "good morning",
        "good afternoon",
        "good evening",
        "nice to meet you",
        "nice to meet you too",
        "pleased to meet you",
        "good to meet you",
        "how are you",
        "how are you doing",
        "hope you are doing well"
    },

    "identity": {

        "what is your name",
        "what's your name",
        "who are you",
        "what are you",
        "what is knowflow ai",
        "introduce yourself"
    },

    "gratitude": {

        "thanks",
        "thank you",
        "thanks a lot",
        "thank you very much",
        "thanks so much",
        "thank you for your help",
        "thank you for the help"
    },

    "help": {

        "help",
        "help me",
        "what can you do",
        "how can you help me",
        "what can i ask you"
    }
}


# =========================================================
# ACTION INTENT DETECTION
# =========================================================

# Detect direct administrative requests using
# general grammatical patterns.

ACTION_REQUEST = re.compile(

    # Optional greeting

    r"^(?:(?:hi|hey|hello)\b[,!:.]* )?"

    # Optional polite prefix

    r"(?:(?:please|kindly),? )?"

    # Requests directed at the assistant

    r"(?:(?:can|could|will|would) you |"
    r"i (?:want|need) you to )?"

    # Additional polite modifiers

    r"(?:(?:please|kindly|just),? )?"

    # General operational verbs

    r"(?:delete|remove|erase|approve|reject|"

    r"submit|cancel|withdraw|update|change|"

    r"modify|edit|reset|send|forward|transfer|"

    r"pay|upload|create|schedule|book|grant|"

    r"revoke|enable|disable|process|issue|"

    r"sign|publish|archive|restore|rename|move)\b"
)


# =========================================================
# QUERY NORMALIZATION
# =========================================================

def normalize_query(question):

    question = unicodedata.normalize(
        "NFKC",
        question
    )

    question = question.casefold()

    question = question.replace(

        "\u2019", "'"

    ).replace(

        "\u2018", "'"
    )

    question = re.sub(
        r"\s+",
        " ",
        question
    )

    return question.strip(
        " \t\r\n.!?,;:"
    )


# =========================================================
# QUERY ROUTING
# =========================================================

def route_query(question):

    # -----------------------------------------------------
    # 1. Security validation
    # -----------------------------------------------------

    security_result = inspect_query(question)

    if not security_result["allowed"]:

        if security_result["reason"] == "query_too_long":

            return "query_too_long"

        return "blocked"

    # -----------------------------------------------------
    # 2. Normalize input
    # -----------------------------------------------------

    normalized = normalize_query(question)

    if not normalized:

        return "empty"

    # -----------------------------------------------------
    # 3. Conversational routing
    # -----------------------------------------------------

    for route, patterns in ROUTE_PATTERNS.items():

        if normalized in patterns:

            return route

    # -----------------------------------------------------
    # 4. Read-only action protection
    # -----------------------------------------------------

    if ACTION_REQUEST.match(normalized):

        return "read_only"

    # -----------------------------------------------------
    # 5. Forward informational questions to RAG
    # -----------------------------------------------------

    return "rag"


# =========================================================
# INTERACTIVE TESTING
# =========================================================

if __name__ == "__main__":

    print("=" * 60)

    print("KNOWFLOW AI - SECURE QUERY ROUTER")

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

        route = route_query(question)

        print("-" * 60)

        print("Route:", route)

        if route in DIRECT_RESPONSES:

            print(
                "Response:",
                DIRECT_RESPONSES[route]
            )

        else:

            print(
                "Forwarded to the RAG pipeline."
            )