from intelligence.evidence_validator import (
    EvidenceValidator,
    INSUFFICIENT_EVIDENCE
)


def main():

    validator = EvidenceValidator()

    # Small unit-test fixture

    sources = [
        {
            "source_id": "S1",
            "text": (
                "Employees receive 18 days of earned leave annually."
            ),
            "policy_id": "HR-101",
            "version": "3.0",
            "valid_from": "2026-10-01",
            "valid_to": None
        }
    ]

    test_cases = [

        {
            "name": "Valid answer",
            "text": "Employees receive 18 days of earned leave.",
            "source_id": "S1",
            "quote": (
                "Employees receive 18 days of earned leave annually."
            ),
            "expected": True
        },

        {
            "name": "Hallucinated numerical value",
            "text": "Employees receive 30 days of earned leave.",
            "source_id": "S1",
            "quote": (
                "Employees receive 18 days of earned leave annually."
            ),
            "expected": False
        },

        {
            "name": "Invalid citation",
            "text": "Employees receive 18 days of earned leave.",
            "source_id": "S99",
            "quote": (
                "Employees receive 18 days of earned leave annually."
            ),
            "expected": False
        },

        {
            "name": "Fabricated quotation",
            "text": "Employees receive unlimited leave.",
            "source_id": "S1",
            "quote": "Employees receive unlimited annual leave.",
            "expected": False
        }
    ]

    passed = 0

    print("=" * 60)
    print("KNOWFLOW AI - EVIDENCE VALIDATION TEST")
    print("=" * 60)

    for test in test_cases:

        response = {

            "status": "answered",

            "claims": [

                {

                    "text": test["text"],

                    "evidence": [

                        {
                            "source_id": test["source_id"],
                            "quote": test["quote"]
                        }
                    ]
                }
            ]
        }

        answer = validator.validate(
            response,
            sources
        )

        accepted = answer != INSUFFICIENT_EVIDENCE

        success = accepted == test["expected"]

        passed += int(success)

        print("-" * 60)
        print(f"Test: {test['name']}")
        print(f"Answer: {answer}")
        print(f"Result: {'PASS' if success else 'FAIL'}")

    print("\n" + "=" * 60)
    print(f"Passed: {passed}/{len(test_cases)}")
    print("=" * 60)

    if passed != len(test_cases):
        raise AssertionError("Evidence validation failed.")


if __name__ == "__main__":

    main()