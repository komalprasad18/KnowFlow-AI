import re

from collections import defaultdict
from datetime import date, timedelta
from time import perf_counter

from intelligence.answer_generator import AnswerGenerator
from intelligence.conflict_engine import ConflictEngine

from intelligence.evidence_validator import (
    INSUFFICIENT_EVIDENCE
)

from intelligence.retrieval_rules import analyze_query

from intelligence.query_router import (
    DIRECT_RESPONSES,
    route_query
)

from intelligence.temporal_engine import TemporalEngine

from intelligence.retrieval_rules import cover_sections

from security.access_control import AccessController


# =========================================================
# TEMPORAL COVERAGE VALIDATION
# =========================================================

def covers(rows, periods):

    intervals = sorted({

        (
            date.fromisoformat(row["valid_from"]),

            date.fromisoformat(row["valid_to"])
            if row["valid_to"]
            else date.max
        )

        for row in rows
    })

    for requested_period in periods:

        cursor = date.fromisoformat(
            requested_period["start"]
        )

        end = date.fromisoformat(
            requested_period["end"]
        )

        for start, stop in intervals:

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


# =========================================================
# QUERY TERM EXTRACTION
# =========================================================

STOP = set(

    "what when where which does have were been "
    "from into under between about current "
    "previous policy policies change changed "
    "changes rules compare comparison before "
    "after their this that".split()
)


def words(text):

    return [

        word.removesuffix("s")

        for word in re.findall(
            r"[a-z]{4,}",
            text.lower()
        )

        if word not in STOP
    ]


# =========================================================
# AUTOMATIC POLICY SELECTION
# =========================================================

def choose_policy(
    question,
    rows,
    ranked
):

    tokens = words(question)

    query = set(tokens)

    if len(query) < 2:

        return None, []

    # Adjacent query terms help identify stronger matches.

    pairs = set(
        zip(tokens, tokens[1:])
    )

    # Preserve cross-encoder ranking as a tie-breaker.

    positions = {

        row["chunk_id"]: index

        for index, row in enumerate(ranked)
    }

    groups = defaultdict(dict)

    # -----------------------------------------------------
    # Identify relevant sections across policy versions
    # -----------------------------------------------------

    for row in rows:

        if row["chunk_type"] == "revision_comparison":
            continue

        body = words(
            row["text"]
        )

        hits = len(
            query.intersection(body)
        )

        # Conservative lexical relevance requirement.

        if hits < 2 or hits * 2 < len(query):

            continue

        document_pairs = zip(
            body,
            body[1:]
        )

        bonus = (

            2 if pairs.intersection(document_pairs)

            else 0
        )

        score = (

            hits + bonus,

            -positions.get(
                row["chunk_id"],
                len(ranked)
            )
        )

        records = groups[
            row["policy_id"]
        ]

        key = row["record_id"]

        # Keep the strongest section per policy version.

        if (

            key not in records

            or score > records[key][0]

        ):

            records[key] = (
                score,
                row
            )

    # -----------------------------------------------------
    # Require supporting evidence from multiple versions
    # -----------------------------------------------------

    totals = {

        policy_id: sum(

            sorted(

                (
                    score[0]

                    for score, row in records.values()
                ),

                reverse=True

            )[:2]
        )

        for policy_id, records in groups.items()

        if len(records) >= 2
    }

    if not totals:

        return None, []

    best = max(
        totals.values()
    )

    winners = [

        policy_id

        for policy_id in totals

        if totals[policy_id] == best
    ]

    # Avoid forcing a policy when the result is ambiguous.

    if len(winners) != 1:

        return None, []

    policy = winners[0]

    leaders = [

        row

        for score, row in groups[policy].values()
    ]

    return policy, leaders


# =========================================================
# MAIN RAG PIPELINE
# =========================================================

class RAGPipeline:

    def __init__(self):

        self._hybrid = None

        self.reranker = None

        self.generator = None

        self.temporal_engine = TemporalEngine()

        self.conflict_engine = ConflictEngine()

        self.access_controller = AccessController()


    # =====================================================
    # LAZY MODEL INITIALIZATION
    # =====================================================

    @property
    def hybrid_retriever(self):

        if self._hybrid is None:

            from retrieval.hybrid_search import (
                HybridRetriever
            )

            self._hybrid = HybridRetriever()

        return self._hybrid


    @property
    def dense_retriever(self):

        return self.hybrid_retriever.dense_retriever


    # =====================================================
    # HYBRID SEARCH AND CROSS-ENCODER RERANKING
    # =====================================================

    def hybrid_rank(
        self,
        question,
        user_role,
        allowed_chunk_ids=None,
        pool_size=20,
        candidate_k=15
    ):

        access = self.access_controller

        allowed = set(

            access.get_allowed_chunk_ids(
                user_role
            )
        )

        # Intersect RBAC and temporal eligibility.

        if allowed_chunk_ids is not None:

            allowed.intersection_update(
                allowed_chunk_ids
            )

        if not allowed:

            return []

        # -------------------------------------------------
        # Dense search + BM25 + Reciprocal Rank Fusion
        # -------------------------------------------------

        candidates = self.hybrid_retriever.search(

            query=question,

            user_role=user_role,

            top_k=pool_size,

            candidate_k=candidate_k,

            allowed_chunk_ids=allowed
        )

        # Recheck authorization before reranking.

        candidates = [

            chunk

            for chunk in access.filter_chunks(
                candidates,
                user_role
            )

            if chunk["chunk_id"] in allowed
        ]

        if not candidates:

            return []

        # -------------------------------------------------
        # Lazy cross-encoder initialization
        # -------------------------------------------------

        if self.reranker is None:

            from retrieval.reranker import Reranker

            self.reranker = Reranker()

        return self.reranker.rerank(

            question,

            candidates,

            top_k=pool_size,

            user_role=user_role
        )


    # =====================================================
    # STANDARD EMPTY RESULT
    # =====================================================

    @staticmethod
    def empty_result(
        status,
        analysis=None
    ):

        return {

            "chunks": [],

            "analysis": analysis,

            "status": status
        }


    # =====================================================
    # RETRIEVAL PIPELINE
    # =====================================================

    def retrieve_details(
        self,
        question,
        configuration="C",
        user_role="employee",
        top_k=5
    ):

        # Configuration retained for API compatibility.

        if str(configuration).upper() != "C":

            raise ValueError(
                "Only configuration C is supported."
            )

        if (

            type(top_k) is not int

            or not 1 <= top_k <= 10

        ):

            raise ValueError(
                "top_k must be an integer from 1 to 10."
            )

        access = self.access_controller

        # -------------------------------------------------
        # 1. ROLE-BASED AUTHORIZATION
        # -------------------------------------------------

        allowed = access.get_allowed_chunk_ids(
            user_role
        )

        if not allowed:

            return self.empty_result(
                "access_denied"
            )

        # -------------------------------------------------
        # 2. QUERY SECURITY AND ROUTING
        # -------------------------------------------------

        route = route_query(question)

        if route != "rag":

            return self.empty_result(
                route
            )

        # -------------------------------------------------
        # 3. QUERY UNDERSTANDING
        # -------------------------------------------------

        analysis = analyze_query(
            question
        )

        intent = analysis["intent"]

        if intent == "clarification":

            return self.empty_result(

                "clarification",

                analysis
            )

        # -------------------------------------------------
        # 4. TEMPORAL AND PERMISSION FILTERING
        # -------------------------------------------------

        eligible_chunks = [

            chunk

            for chunk in self.temporal_engine.select(

                analysis,

                user_role=user_role

            )

            if chunk["chunk_id"] in allowed
        ]

        if not eligible_chunks:

            return self.empty_result(

                "insufficient_evidence",

                analysis
            )

        # -------------------------------------------------
        # 5. HYBRID RETRIEVAL
        # -------------------------------------------------

        def rank(rows):

            eligible_ids = {

                row["chunk_id"]

                for row in rows
            }

            return self.hybrid_rank(

                question,

                user_role=user_role,

                allowed_chunk_ids=eligible_ids
            )

        ranked = rank(
            eligible_chunks
        )

        if not ranked:

            return self.empty_result(

                "insufficient_evidence",

                analysis
            )

        # -------------------------------------------------
        # 6. MULTI-SECTION EVIDENCE COVERAGE
        # -------------------------------------------------

        ranked = cover_sections(

            question=question,

            analysis=analysis,

            ranked=ranked,

            eligible_chunks=eligible_chunks,

            top_k=top_k,

            role=user_role,

            access=access
        )

        # -------------------------------------------------
        # 7. AUTOMATIC COMPARISON POLICY SELECTION
        # -------------------------------------------------

        if (

            ranked

            and intent == "comparison"

            and not analysis["policy_ids"]

        ):

            policy, leaders = choose_policy(

                question,

                eligible_chunks,

                ranked
            )

            if policy:

                analysis["focused_policy_id"] = (
                    policy
                )

                analysis["policy_selection_method"] = (
                    "multi_version_support"
                )

                # Restrict comparison to the selected
                # policy's authorized eligible sections.

                eligible_chunks = [

                    row

                    for row in eligible_chunks

                    if row["policy_id"] == policy
                ]

                # Perform focused hybrid retrieval.

                focused = rank(
                    eligible_chunks
                )

                by_id = {

                    row["chunk_id"]: row

                    for row in focused
                }

                # Reserve evidence from relevant versions.

                promoted = [

                    by_id.pop(

                        row["chunk_id"],

                        row
                    )

                    for row in leaders
                ]

                ranked = (

                    promoted

                    + list(by_id.values())
                )

        if not ranked:

            return self.empty_result(

                "insufficient_evidence",

                analysis
            )

        # -------------------------------------------------
        # 8. TEMPORAL AND VERSION COVERAGE VALIDATION
        # -------------------------------------------------

        policies = (

            analysis["policy_ids"]

            or [ranked[0]["policy_id"]]
        )

        if (

            intent in ("comparison", "period")

            or analysis["versions"]

        ):

            for policy in policies:

                rows = [

                    chunk

                    for chunk in eligible_chunks

                    if chunk["policy_id"] == policy

                    and chunk["chunk_type"]
                    != "revision_comparison"
                ]

                available_versions = {

                    row["version"]

                    for row in rows
                }

                missing_versions = (

                    set(analysis["versions"])

                    - available_versions
                )

                if (

                    not rows

                    or not covers(

                        rows,

                        analysis["periods"]
                    )

                    or missing_versions

                ):

                    return self.empty_result(

                        "coverage_gap",

                        analysis
                    )

        # -------------------------------------------------
        # 9. CONFLICT RESOLUTION
        # -------------------------------------------------

        resolution = self.conflict_engine.resolve(

            analysis,

            ranked,

            eligible_chunks,

            top_k=top_k
        )

        status = resolution["status"]

        if status not in (

            "consistent",

            "version_change"

        ):

            return self.empty_result(

                status,

                analysis
            )

        chunks = resolution["chunks"]

        # -------------------------------------------------
        # 10. FINAL RETRIEVAL AUTHORIZATION
        # -------------------------------------------------

        if not access.verify_chunks(

            chunks,

            user_role

        ):

            return self.empty_result(

                "access_denied",

                analysis
            )

        # Validate explicitly requested policies.

        retrieved_policies = {

            chunk["policy_id"]

            for chunk in chunks
        }

        missing_policies = (

            set(analysis["policy_ids"])

            - retrieved_policies
        )

        if missing_policies:

            return self.empty_result(

                "coverage_gap",

                analysis
            )

        return {

            "chunks": chunks,

            "analysis": analysis,

            "status": status
        }


    # =====================================================
    # RETRIEVAL-ONLY INTERFACE
    # =====================================================

    def retrieve(
        self,
        question,
        configuration="C",
        user_role="employee",
        top_k=5
    ):

        result = self.retrieve_details(

            question=question,

            configuration=configuration,

            user_role=user_role,

            top_k=top_k
        )

        return result["chunks"]


    # =====================================================
    # END-TO-END QUESTION ANSWERING
    # =====================================================

    def ask(
        self,
        question,
        configuration="C",
        user_role="employee",
        top_k=5
    ):

        total_start = perf_counter()

        # -------------------------------------------------
        # Retrieve relevant policy evidence
        # -------------------------------------------------

        result = self.retrieve_details(

            question=question,

            configuration=configuration,

            user_role=user_role,

            top_k=top_k
        )

        generation_start = perf_counter()

        chunks = result["chunks"]

        analysis = result["analysis"]

        status = result["status"]

        method = "direct"

        verify = self.access_controller.verify_chunks

        # -------------------------------------------------
        # Direct conversational and security responses
        # -------------------------------------------------

        if status in DIRECT_RESPONSES:

            answer = DIRECT_RESPONSES[status]

        # -------------------------------------------------
        # Clarification
        # -------------------------------------------------

        elif status == "clarification":

            answer = analysis.get(

                "message",

                "Please specify the policy dates "
                "or versions."
            )

        # -------------------------------------------------
        # Incomplete temporal coverage
        # -------------------------------------------------

        elif status == "coverage_gap":

            answer = (

                "I could not verify all requested "
                "policies, periods or versions."
            )

        # -------------------------------------------------
        # Unresolved policy conflicts
        # -------------------------------------------------

        elif status == "unresolved_overlap":

            answer = (

                "The policy versions overlap. "
                "Please contact the policy owner."
            )

        # -------------------------------------------------
        # Insufficient evidence
        # -------------------------------------------------

        elif not chunks:

            answer = INSUFFICIENT_EVIDENCE

        # -------------------------------------------------
        # Authorization before generation
        # -------------------------------------------------

        elif not verify(

            chunks,

            user_role

        ):

            chunks = []

            status = "access_denied"

            answer = INSUFFICIENT_EVIDENCE

        # -------------------------------------------------
        # Evidence-grounded answer generation
        # -------------------------------------------------

        else:

            if self.generator is None:

                self.generator = AnswerGenerator()

            method = "generated"

            answer = self.generator.generate(

                question=question,

                chunks=chunks,

                user_role=user_role,

                analysis=analysis,

                resolution_status=status
            )

            # Identify validation fallback responses.

            if answer.startswith(
                "Policy excerpts only."
            ):

                method = "policy_excerpt"

            # Recheck authorization after generation.

            if not verify(

                chunks,

                user_role

            ):

                chunks = []

                status = "access_denied"

                answer = INSUFFICIENT_EVIDENCE

                method = "direct"

        # -------------------------------------------------
        # Performance measurement in milliseconds
        # -------------------------------------------------

        end = perf_counter()

        retrieval_time = (

            generation_start - total_start

        ) * 1000

        generation_time = (

            end - generation_start

        ) * 1000

        total_time = (

            end - total_start

        ) * 1000

        # -------------------------------------------------
        # Standard API response
        # -------------------------------------------------

        return {

            "question": question,

            "configuration": "C",

            "answer": answer,

            "answer_method": method,

            "sources": chunks,

            "query_analysis": analysis,

            "resolution_status": status,

            "retrieval_time": round(
                retrieval_time,
                4
            ),

            "generation_time": round(
                generation_time,
                4
            ),

            "total_time": round(
                total_time,
                4
            )
        }


    # =====================================================
    # RESOURCE CLEANUP
    # =====================================================

    def close(self):

        try:

            if self._hybrid is not None:

                self._hybrid.close()

        finally:

            if self.generator is not None:

                self.generator.close()

            self._hybrid = None

            self.reranker = None

            self.generator = None


# =========================================================
# INTERACTIVE CLI
# =========================================================

if __name__ == "__main__":

    pipeline = RAGPipeline()

    print("=" * 65)
    print("KNOWFLOW AI - UNIFIED RAG PIPELINE")
    print("=" * 65)

    try:

        while True:

            question = input(
                "\nYou: "
            ).strip()

            if question.lower() in {"exit", "quit"}:

                break

            if not question:

                continue

            try:

                response = pipeline.ask(
                    question
                )

                print("\nKnowFlow AI:")

                print(response["answer"])

                print(
                    "\nMethod:",
                    response["answer_method"]
                )

                print(
                    "Resolution:",
                    response["resolution_status"]
                )

                print(
                    "Retrieved chunks:",
                    len(response["sources"])
                )

                print(
                    "Response time:",
                    round(
                        response["total_time"] / 1000,
                        3
                    ),
                    "seconds"
                )

            except Exception as exc:

                print(
                    "Request failed:",
                    type(exc).__name__
                )

    finally:

        pipeline.close()