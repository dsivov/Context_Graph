"""A timed diagnostic query neither reads nor writes the query cache; entity extraction's cache is untouched."""
import asyncio

from lightrag.utils import (CacheData, bypass_query_cache, handle_cache, query_cache_bypassed,
                            reset_query_cache_bypass, save_to_cache)


class Store:
    def __init__(self):
        self.global_config = {"enable_llm_cache": True, "enable_llm_cache_for_entity_extract": True}
        self.rows = {}

    async def get_by_id(self, key):
        return self.rows.get(key)

    async def upsert(self, data):
        self.rows.update(data)


def _run(store, mode):
    async def go():
        await save_to_cache(store, CacheData(args_hash="h", content="answer", prompt="q", mode=mode,
                                             cache_type="query"))
        return await handle_cache(store, "h", "q", mode, cache_type="query")
    return asyncio.run(go())


def test_a_bypassed_query_is_not_cached_or_answered_from_cache():
    store = Store()
    assert _run(store, "mix")                                 # normal: cached and read back
    token = bypass_query_cache(True)
    try:
        assert query_cache_bypassed()
        fresh = Store()
        assert _run(fresh, "mix") is None and not fresh.rows   # nothing written, nothing read
        assert _run(store, "mix") is None                      # an existing entry is not used
    finally:
        reset_query_cache_bypass(token)
    assert not query_cache_bypassed()


def test_a_query_answered_from_the_cache_is_reported():
    from lightrag.utils import set_query_cache_hit_hook
    hits = []
    set_query_cache_hit_hook(hits.append)
    try:
        store = Store()
        _run(store, "mix")                                     # saved, then read back
        _run(store, "default")                                 # extraction: not reported
        token = bypass_query_cache(True)
        try:
            _run(store, "mix")                                 # bypassed: no read, nothing to report
        finally:
            reset_query_cache_bypass(token)
    finally:
        set_query_cache_hit_hook(None)
    assert hits == ["query"]


def test_extraction_cache_is_unaffected():
    token = bypass_query_cache(True)
    try:
        store = Store()
        assert _run(store, "default")
    finally:
        reset_query_cache_bypass(token)
