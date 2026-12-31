import math


def parse_evidence_groups(evidence):

    if not isinstance(evidence, str) or not evidence.strip():
        return []

    return [
        {item.strip() for item in group.split("|") if item.strip()}
        for group in evidence.split(";")
        if group.strip()
    ]


def calculate_metrics(retrieved_ids, evidence_groups, k=5):

    if k <= 0:
        raise ValueError("k must be greater than zero")

    if not evidence_groups:
        return None

    retrieved_ids = retrieved_ids[:k]

    relevant_ids = set().union(*evidence_groups)

    retrieved_set = set(retrieved_ids)
    matched_ids = retrieved_set.intersection(relevant_ids)

    # Precision@K
    precision = len(matched_ids) / k

    # Group-aware Recall@K
    matched_groups = sum(
        bool(group.intersection(retrieved_set))
        for group in evidence_groups
    )

    recall = matched_groups / len(evidence_groups)

    # Hit Rate@K
    hit_rate = int(bool(matched_ids))

    # Mean Reciprocal Rank (per question)
    reciprocal_rank = 0.0

    for rank, record_id in enumerate(retrieved_ids, start=1):

        if record_id in relevant_ids:
            reciprocal_rank = 1 / rank
            break

    # nDCG@K
    dcg = 0.0
    seen = set()

    for rank, record_id in enumerate(retrieved_ids, start=1):

        if record_id in relevant_ids and record_id not in seen:
            dcg += 1 / math.log2(rank + 1)

        seen.add(record_id)

    ideal_hits = min(len(relevant_ids), k)

    idcg = sum(
        1 / math.log2(rank + 1)
        for rank in range(1, ideal_hits + 1)
    )

    ndcg = dcg / idcg if idcg else 0.0

    # Complete Evidence
    complete_evidence = int(
        matched_groups == len(evidence_groups)
    )

    return {
        "precision": precision,
        "recall": recall,
        "hit_rate": hit_rate,
        "mrr": reciprocal_rank,
        "ndcg": ndcg,
        "complete_evidence": complete_evidence
    }


if __name__ == "__main__":

    evidence = "A|B;C|D"

    retrieved = ["X", "A", "C"]

    groups = parse_evidence_groups(evidence)

    results = calculate_metrics(retrieved, groups, k=3)

    for metric, value in results.items():
        print(f"{metric}: {value:.4f}")