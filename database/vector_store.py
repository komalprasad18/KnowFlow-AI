import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from qdrant_client import QdrantClient, models

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data" / "processed" / "embeddings.json"
QDRANT_PATH = BASE_DIR / "storage" / "qdrant"

COLLECTION_NAME = "knowflow_policies"


def get_client():

    QDRANT_PATH.mkdir(parents=True, exist_ok=True)

    return QdrantClient(path=str(QDRANT_PATH))


def store_embeddings():

    with open(INPUT_PATH, encoding="utf-8") as file:
        data = json.load(file)

    records = data["records"]
    dimension = data["embedding_dimension"]

    if not records:
        raise ValueError("No embeddings available.")

    client = get_client()

    try:

        print("=" * 60)
        print("KNOWFLOW AI - QDRANT VECTOR STORAGE")
        print("=" * 60)

        # Create collection
        if not client.collection_exists(COLLECTION_NAME):

            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=dimension,
                    distance=models.Distance.COSINE
                )
            )

            print("Collection created:", COLLECTION_NAME)

        else:
            print("Collection already exists:", COLLECTION_NAME)

            config = client.get_collection(
                COLLECTION_NAME
            ).config.params.vectors

            if config.size != dimension:
                raise ValueError("Embedding dimension mismatch.")

            if config.distance != models.Distance.COSINE:
                raise ValueError("Distance metric mismatch.")

        points = []

        for record in records:

            point_id = str(
                uuid5(NAMESPACE_URL, record["chunk_id"])
            )

            payload = {
                key: value
                for key, value in record.items()
                if key != "embedding"
            }

            payload["embedding_model"] = data["model_name"]

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=record["embedding"],
                    payload=payload
                )
            )

        # Insert or update vectors
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True
        )

        # Verify stored records
        total_points = client.count(
            collection_name=COLLECTION_NAME,
            exact=True
        ).count

        print("\nCollection statistics:")
        print("Collection name:", COLLECTION_NAME)
        print("Embedding dimension:", dimension)
        print("Input records:", len(records))
        print("Stored points:", total_points)
        print("Distance metric: Cosine")
        print("Storage path:", QDRANT_PATH)

        if total_points != len(records):
            raise ValueError(
                "Point count mismatch. Check for stale records."
            )

        print("\nVECTOR STORAGE SUCCESSFUL")

    finally:
        client.close()


if __name__ == "__main__":

    store_embeddings()