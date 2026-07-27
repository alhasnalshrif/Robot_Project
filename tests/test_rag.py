from volt.knowledge.store import KnowledgeStore


def test_rag_replaces_documents_and_ranks_bm25_matches(tmp_path):
    store = KnowledgeStore(str(tmp_path / 'knowledge.db'))
    store.ensure_schema()
    assert store.replace_document('network.txt', '.txt', 'The networking laboratory has routers and switches.') == 1
    store.replace_document('general.txt', '.txt', 'The university cafeteria opens at noon.')
    results = store.search('networking routers')
    assert results[0]['source'] == 'network.txt'
    assert results[0]['bm25_score'] > 0
    store.replace_document('network.txt', '.txt', 'The new networking laboratory is in Lab 4.')
    assert len([item for item in store.documents() if item['filename'] == 'network.txt']) == 1
    assert store.search('routers') == []
