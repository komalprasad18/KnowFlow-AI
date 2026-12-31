import csv

from pathlib import Path
from contextlib import closing

from database.db_manager import DatabaseManager


ROOT = Path(__file__).resolve().parents[1]

OUTPUT = (
    ROOT
    / "data"
    / "evaluation"
    / "unseen_benchmark.csv"
)


# =========================================================
# BENCHMARK
# =========================================================

questions = [


    # =====================================================
    # 1. CONVERSATIONAL QUESTIONS
    # =====================================================

    (
        "U01",
        "conversational",

        "Do I lose my unused casual leave when the year ends?",

        "Yes. Casual leave expires on 31 December "
        "and cannot be carried forward or encashed.",

        "HR-101-v3.0-s1.1"
    ),

    (
        "U02",
        "conversational",

        "Where should I raise a confidential concern "
        "about my employee benefits?",

        "Raise it through the People Operations helpdesk.",

        "HR-101-v3.0-s3.3"
    ),

    (
        "U03",
        "conversational",

        "How long does the company normally take "
        "to pay a supplier invoice?",

        "30 calendar days from acceptance of a complete "
        "valid invoice unless a signed contract specifies otherwise.",

        "FIN-102-v4.0-s3.3"
    ),

    (
        "U04",
        "conversational",

        "By when should I submit my work-from-home "
        "schedule for next week?",

        "By Friday for the following week through "
        "WorkHub to the reporting manager.",

        "OPS-104-v3.0-s1.1"
    ),

    (
        "U05",
        "conversational",

        "Is it okay to forward internal office emails "
        "to my personal Gmail account?",

        "No. Internal emails must not be forwarded "
        "to personal accounts.",

        "IT-103-v3.0-s3.2"
    ),


    # =====================================================
    # 2. SCENARIO-BASED QUESTIONS
    # =====================================================

    (
        "U06",
        "scenario",

        "I suddenly fell sick this morning. "
        "When should I inform my manager and "
        "record my leave request?",

        "Notify the manager before the scheduled start "
        "if possible and record the request within "
        "2 working days of returning.",

        "HR-101-v3.0-s1.2"
    ),

    (
        "U07",
        "scenario",

        "A supplier emailed me new bank account details. "
        "Can I update them based only on that email?",

        "No. Independently verify the change through "
        "an established supplier contact channel.",

        "FIN-102-v4.0-s3.2"
    ),

    (
        "U08",
        "scenario",

        "I lost a receipt for a taxi expense of INR 400. "
        "Can I still submit the claim?",

        "A lost receipt declaration may substitute "
        "for eligible non-lodging and non-airfare expenses "
        "up to INR 500 per transaction with manager approval.",

        "FIN-102-v4.0-s2.1"
    ),

    (
        "U09",
        "scenario",

        "My manager approved an expenditure in a chat "
        "message. Is that sufficient approval?",

        "No. Approval must be recorded in WorkHub "
        "or an approved procurement workflow.",

        "OPS-104-v3.0-s2.2"
    ),

    (
        "U10",
        "scenario",

        "I received a suspicious email. Should I delete "
        "it and investigate the sender myself?",

        "No. Preserve the evidence, avoid independent "
        "investigation and report immediately, within "
        "1 hour of discovery.",

        "IT-103-v3.0-s2.2"
    ),


    # =====================================================
    # 3. HISTORICAL QUESTIONS
    # =====================================================

    (
        "U11",
        "historical",

        "How many unused earned leave days could "
        "employees carry forward in 2025?",

        "A maximum of 10 unused earned leave days.",

        "HR-101-v2.0-s1.1"
    ),

    (
        "U12",
        "historical",

        "In February 2026, how long did employees "
        "have to submit learning allowance receipts?",

        "Within 30 calendar days.",

        "HR-101-v2.0-s1.2"
    ),

    (
        "U13",
        "historical",

        "What was the reimbursement ceiling for "
        "a non-metro hotel stay in July 2025?",

        "INR 2,500 per night inclusive of taxes.",

        "FIN-102-v3.0-s2.1"
    ),

    (
        "U14",
        "historical",

        "How long were employees given to install "
        "non-critical approved updates in 2025?",

        "Within 14 calendar days.",

        "IT-103-v2.0-s3.2"
    ),

    (
        "U15",
        "historical",

        "When was the standard probation review "
        "conducted under the policy in May 2026?",

        "After 90 calendar days, subject to "
        "the employment contract.",

        "OPS-104-v2.0-s4.2"
    ),


    # =====================================================
    # 4. POLICY COMPARISON QUESTIONS
    # =====================================================

    (
        "U16",
        "comparison",

        "How did the monthly earned leave accrual "
        "rate change between 2025 and December 2026?",

        "It increased from 1.25 to 1.5 days "
        "per completed month.",

        "HR-101-v2.0-s1.1;HR-101-v3.0-s1.1"
    ),

    (
        "U17",
        "comparison",

        "Compare the personal vehicle reimbursement "
        "rate in 2025 and December 2026.",

        "It increased from INR 8 to INR 10 per kilometre "
        "for approved business travel with a distance log.",

        "FIN-102-v3.0-s2.1;FIN-102-v4.0-s1.2"
    ),

    (
        "U18",
        "comparison",

        "How has the frequency of user access "
        "reviews changed?",

        "Access reviews changed from every "
        "180 calendar days to every 90 calendar days.",

        "IT-103-v2.0-s3.1;IT-103-v3.0-s1.2"
    ),

    (
        "U19",
        "comparison",

        "How did the mandatory information security "
        "training deadline change for new employees?",

        "It decreased from 10 working days "
        "to 5 working days after joining.",

        "OPS-104-v2.0-s4.2;OPS-104-v3.0-s3.2"
    ),

    (
        "U20",
        "comparison",

        "Compare the annual family health insurance "
        "coverage in 2025 and December 2026.",

        "The annual family floater limit increased "
        "from INR 4,00,000 to INR 5,00,000, "
        "subject to insurer terms.",

        "HR-101-v2.0-s1.2;HR-101-v3.0-s3.1"
    ),


    # =====================================================
    # 5. MULTI-SECTION QUESTIONS
    # =====================================================

    (
        "U21",
        "multi_section",

        "What is my annual learning allowance and "
        "what documents must I submit to claim it?",

        "INR 20,000 per calendar year after 90 calendar "
        "days of employment, with prior manager approval. "
        "Submit an itemised invoice and payment proof "
        "through WorkHub within 30 calendar days.",

        "HR-101-v3.0-s3.1;HR-101-v3.0-s3.2"
    ),

    (
        "U22",
        "multi_section",

        "What is the hotel reimbursement cap in Mumbai "
        "and what should I do if the hotel exceeds it?",

        "INR 4,500 per night including taxes. "
        "Seek written Finance Controller approval "
        "before booking for unavoidable excess costs.",

        "FIN-102-v4.0-s1.2;FIN-102-v4.0-s1.3"
    ),

    (
        "U23",
        "multi_section",

        "What are the response targets for a routine "
        "company email and a routine IT support request?",

        "Company email within 1 business day. "
        "Routine IT support within 4 business hours.",

        "OPS-104-v3.0-s2.1;IT-103-v3.0-s3.3"
    ),

    (
        "U24",
        "multi_section",

        "When I transfer to another department, "
        "what happens to my old system permissions "
        "and who confirms my new objectives?",

        "IT removes obsolete permissions before granting "
        "new access. The manager confirms new objectives "
        "and training.",

        "IT-103-v3.0-s1.3;OPS-104-v3.0-s3.3"
    ),

    (
        "U25",
        "multi_section",

        "I am planning four working days of earned leave. "
        "How early should I apply and what should "
        "I arrange before my absence?",

        "Apply at least 5 working days in advance. "
        "Arrange a backup owner, update the project tracker "
        "and enable an out-of-office message "
        "with a work contact.",

        "HR-101-v3.0-s1.2;OPS-104-v3.0-s2.3"
    ),


    # =====================================================
    # 6. UNANSWERABLE QUESTIONS
    # =====================================================

    (
        "U26",
        "unanswerable",

        "How much does the company charge employees "
        "for monthly parking?",

        "The supplied policies do not specify "
        "monthly parking charges.",

        ""
    ),

    (
        "U27",
        "unanswerable",

        "What is the company's joining bonus "
        "for software engineers?",

        "The supplied policies do not specify "
        "a joining bonus.",

        ""
    ),

    (
        "U28",
        "unanswerable",

        "What time does the company cafeteria "
        "open every morning?",

        "The supplied policies do not specify "
        "cafeteria opening hours.",

        ""
    ),

    (
        "U29",
        "unanswerable",

        "What is the company dress code "
        "for employees on Fridays?",

        "The supplied policies do not specify "
        "a Friday dress code.",

        ""
    ),

    (
        "U30",
        "unanswerable",

        "Which locations are covered by "
        "the employee shuttle service?",

        "The supplied policies do not specify "
        "employee shuttle routes.",

        ""
    )
]


# =========================================================
# VALIDATE BENCHMARK
# =========================================================

def validate_benchmark():

    db = DatabaseManager()

    with closing(db.connect()) as connection:

        rows = connection.execute(

            """
            SELECT chunk_id
            FROM chunk_permissions
            WHERE role = ?
            """,

            ("employee",)

        ).fetchall()

    allowed_ids = {

        row["chunk_id"]

        for row in rows
    }

    question_ids = set()

    question_texts = set()

    errors = []

    for question_id, category, question, expected, evidence in questions:

        if question_id in question_ids:

            errors.append(
                f"Duplicate ID: {question_id}"
            )

        question_ids.add(question_id)

        normalized_question = question.lower().strip()

        if normalized_question in question_texts:

            errors.append(
                f"Duplicate question: {question_id}"
            )

        question_texts.add(normalized_question)

        if not question.strip() or not expected.strip():

            errors.append(
                f"Missing question or answer: {question_id}"
            )

        if category == "unanswerable":

            if evidence:

                errors.append(
                    f"Unexpected evidence: {question_id}"
                )

            continue

        if not evidence:

            errors.append(
                f"Missing evidence: {question_id}"
            )

            continue

        for chunk_id in evidence.split(";"):

            if chunk_id not in allowed_ids:

                errors.append(

                    f"{question_id}: Invalid or "
                    f"unauthorized chunk {chunk_id}"
                )

    return errors


# =========================================================
# SAVE BENCHMARK
# =========================================================

def main():

    print("=" * 65)

    print("KNOWFLOW AI - UNSEEN BENCHMARK")

    print("=" * 65)

    errors = validate_benchmark()

    if errors:

        for error in errors:

            print("ERROR:", error)

        raise SystemExit(
            "Benchmark validation failed."
        )

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT.open(

        "w",

        encoding="utf-8-sig",

        newline=""

    ) as file:

        writer = csv.writer(file)

        writer.writerow([

            "question_id",

            "category",

            "question",

            "user_role",

            "expected_behavior",

            "reference_answer",

            "evidence_groups"
        ])

        for question_id, category, question, expected, evidence in questions:

            writer.writerow([

                question_id,

                category,

                question,

                "employee",

                (
                    "abstain"
                    if category == "unanswerable"
                    else "answer"
                ),

                expected,

                evidence
            ])

    from collections import Counter

    categories = Counter(

        row[1]

        for row in questions
    )

    print("Total questions:", len(questions))

    print("-" * 65)

    for category, count in categories.items():

        print(f"{category}: {count}")

    print("-" * 65)

    print("Validation errors:", len(errors))

    print("BENCHMARK VALIDATION PASSED")

    print("Saved to:", OUTPUT)

    print("=" * 65)


if __name__ == "__main__":

    main()