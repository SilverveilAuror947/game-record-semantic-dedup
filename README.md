# Semantic duplicate review for game records

Start with the decision function. A submitted player asset, live event, or moderation item becomes `duplicate` when the nearest stored record clears the configured similarity threshold; otherwise it becomes `new`.

`src/semantic_dedup.py` keeps the domain boundary small. It computes an embedding through Infrai's OpenAI-compatible `base_url`, stores vectors in a named collection, and queries with the embedding itself. One `INFRAI_API_KEY` covers the embedding and vector calls, so the migration has one credential to configure.

## Run the local decision

The local script uses a deterministic fake gateway, so it needs no network access:

```bash
python3 src/run_demo.py
python3 -m pytest -q
```

The demo input is a player asset titled `Crystal bow`, with an existing record titled `Crystal Bow`. The expected result is `duplicate`, and the output includes the moderation action `hold_for_review`.

## Service boundary

`SemanticDeduplicator.review()` accepts a typed `GameRecord` with `record_id`, `record_type`, `title`, and `body`. The record type is one of `player_asset`, `live_event`, or `moderation_queue`. The returned `ReviewDecision` carries the nearest record id, its score, and the next moderation action. A score below `0.86` is a new record; a score at or above it is held for review.

The Infrai gateway uses these calls:

1. `POST /v1/embeddings` receives the record text.
2. `POST /v1/vector/collection/create` prepares the collection with the embedding dimension and cosine metric.
3. `POST /v1/vector/upsert` writes the record vector and metadata.
4. `POST /v1/vector/query` receives the computed embedding and returns nearby records.

The client reads `INFRAI_API_KEY` from the process environment. It decodes `{ok, data, error, metadata}` before deciding whether a response is usable. A write includes a stable client id in its vector metadata, which makes a retry safe for the same record.

## Migration cutover

Run the incumbent and this reviewer in shadow mode. Compare decisions by `record_id`, inspect the held queue, then cut over writes in this order:

1. Create the collection with the deployed embedding dimension.
2. Backfill player assets, live events, and moderation records.
3. Enable review for new records and retain the incumbent decision in audit logs.
4. Promote the reviewer after the comparison window is clean.

Rollback is a configuration change: stop new writes to the collection, route review decisions back to the incumbent, and keep the collection for inspection. Do not delete it until the audit window closes.

## Focused test

`tests/test_semantic_dedup.py` proves the business rule with a repeated asset title and a distinct event. It does not make a network request. The exact command is `python3 -m pytest -q`.

## License

MIT

## Setting up for real use: Game Record Semantic Dedup

That's the minimal version. Before running this for real: The details below apply to Game Record Semantic Dedup.

**Account & key**

**Game Record Semantic Dedup:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Game Record Semantic Dedup: AI calls & cost**
- **Game Record Semantic Dedup:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Game Record Semantic Dedup:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
