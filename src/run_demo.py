from semantic_dedup import GameRecord, SemanticDeduplicator


class DemoStore:
    def __init__(self) -> None:
        self.records = [{"id": "asset-001", "score": 0.94}]

    def embedding(self, text: str) -> list[float]:
        return [1.0, 0.0]

    def query(self, vector: list[float], top_k: int) -> list[dict[str, object]]:
        return self.records[:top_k]

    def upsert(self, record: GameRecord, vector: list[float]) -> None:
        pass


if __name__ == "__main__":
    record = GameRecord("asset-002", "player_asset", "Crystal bow", "Blue crystal bow for the launch event")
    decision = SemanticDeduplicator(DemoStore()).review(record)
    print(decision)
