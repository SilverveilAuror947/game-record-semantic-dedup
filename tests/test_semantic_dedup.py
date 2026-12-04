from src.semantic_dedup import GameRecord, SemanticDeduplicator


class Store:
    def embedding(self, text: str) -> list[float]:
        return [0.8, 0.2]

    def query(self, vector: list[float], top_k: int) -> list[dict[str, object]]:
        return [{"id": "asset-001", "score": 0.91}]

    def upsert(self, record: GameRecord, vector: list[float]) -> None:
        self.saved = record.record_id


def test_similar_asset_is_held_for_review() -> None:
    decision = SemanticDeduplicator(Store()).review(GameRecord("asset-002", "player_asset", "Crystal bow", "A blue crystal bow"))
    assert decision.state == "duplicate"
    assert decision.nearest_record_id == "asset-001"
    assert decision.action == "hold_for_review"
