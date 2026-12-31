import json
import os
import secrets
import unittest

from unittest.mock import patch

from fastapi.testclient import TestClient

from api import main as api

from intelligence.rag_pipeline import RAGPipeline


# =========================================================
# RESTRICTED POLICY TEST CASES
# =========================================================

CASES = [

    (
        "HR-101-v3.0-s2.2",

        "hr_officer",

        "Under HR-101 on 26 December 2026, "
        "what are the interview and selection stages?"
    ),

    (
        "FIN-102-v4.0-s3.1",

        "finance_officer",

        "Under FIN-102 on 26 December 2026, "
        "which purchase approvals and quotes are required?"
    ),

    (
        "FIN-102-v3.0-s2.2",

        "finance_officer",

        "Under FIN-102 on 15 June 2025, "
        "what were the procurement approvals "
        "and quote requirements?"
    )
]


# =========================================================
# EVIDENCE ISOLATION TEST SUITE
# =========================================================

class EvidenceIsolation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        print("\n" + "=" * 70)

        print("KNOWFLOW AI - EVIDENCE ISOLATION TEST")

        print("=" * 70)

        # Temporary authentication credentials.

        cls.keys = {

            role: secrets.token_hex(24)

            for role in (

                "employee",

                "hr_officer",

                "finance_officer"
            )
        }

        context = cls.enterClassContext

        # Temporarily replace authentication keys.

        context(

            patch.dict(

                api.ROLE_KEYS,

                cls.keys,

                clear=True
            )
        )

        # Use a temporary Gemini credential.

        context(

            patch.dict(

                os.environ,

                GEMINI_API_KEY="offline-test"
            )
        )

        # Mock Gemini only.

        fake_client = context(

            patch("google.genai.Client")
        )

        cls.send = (

            fake_client.return_value

            .models.generate_content
        )

        # Controlled response prevents external API calls.

        cls.send.return_value.text = json.dumps({

            "status": "insufficient_evidence",

            "claims": []
        })

        # Initialize the real RAG pipeline.

        cls.pipeline = RAGPipeline()

        cls.addClassCleanup(
            cls.pipeline.close
        )

        context(

            patch.object(

                api,

                "get_pipeline",

                return_value=cls.pipeline
            )
        )

        cls.client = context(

            TestClient(api.app)
        )


    # =====================================================
    # TEST 1 - ROLE-BASED EVIDENCE ISOLATION
    # =====================================================

    def test_role_isolation(self):

        for target, owner, question in CASES:

            for role, key in self.keys.items():

                with self.subTest(

                    role=role,

                    target=target
                ):

                    self.send.reset_mock()

                    print("\n" + "-" * 70)

                    print("Role:", role)

                    print("Question:", question)

                    print("Target chunk:", target)

                    print("Authorized role:", owner)

                    # Send request through the actual API.

                    response = self.client.post(

                        "/ask",

                        headers={

                            "X-API-Key": key
                        },

                        json={

                            "question": question,

                            "top_k": 5
                        }
                    )

                    self.assertEqual(

                        response.status_code,

                        200
                    )

                    # Confirm that the generation stage
                    # received an evidence payload.

                    self.send.assert_called_once()

                    # Inspect the outgoing Gemini payload.

                    payload = json.loads(

                        self.send.call_args.kwargs[
                            "contents"
                        ]
                    )

                    documents = payload[
                        "policy_evidence"
                    ]

                    retrieved_ids = {

                        document["chunk_id"]

                        for document in documents
                    }

                    print(

                        "Retrieved IDs:",

                        sorted(retrieved_ids)
                    )

                    self.assertTrue(retrieved_ids)

                    # Every outgoing chunk must be authorized.

                    self.assertTrue(

                        self.pipeline.access_controller
                        .verify_chunks(

                            documents,

                            role
                        )
                    )

                    # Check every known restricted section.

                    for chunk_id, permitted_role, _ in CASES:

                        if role != permitted_role:

                            self.assertNotIn(

                                chunk_id,

                                retrieved_ids,

                                "Unauthorized evidence "
                                "reached the generation stage."
                            )

                            self.assertNotIn(

                                chunk_id,

                                response.text,

                                "Unauthorized chunk ID "
                                "appeared in API response."
                            )

                    # Verify positive and negative access.

                    expected_access = role == owner

                    actual_access = (

                        target in retrieved_ids
                    )

                    print(

                        "Expected access:",

                        expected_access
                    )

                    print(

                        "Actual access:",

                        actual_access
                    )

                    self.assertEqual(

                        actual_access,

                        expected_access,

                        "Unexpected retrieval result."
                    )

                    # Raw internal page context should
                    # never be passed as a separate field.

                    for document in documents:

                        self.assertNotIn(

                            "page_context",

                            document
                        )

                    print("Result: PASS")


    # =====================================================
    # TEST 2 - UNKNOWN ROLE
    # =====================================================

    def test_unknown_role(self):

        print("\n" + "-" * 70)

        print("Testing unknown role")

        self.send.reset_mock()

        result = self.pipeline.ask(

            CASES[0][2],

            user_role="unknown_role"
        )

        self.assertEqual(

            result["resolution_status"],

            "access_denied"
        )

        self.assertEqual(

            result["sources"],

            []
        )

        # Unauthorized users must never reach Gemini.

        self.send.assert_not_called()

        print("Result: PASS")


# =========================================================
# EXECUTE TESTS
# =========================================================

if __name__ == "__main__":

    unittest.main(
        verbosity=2
    )