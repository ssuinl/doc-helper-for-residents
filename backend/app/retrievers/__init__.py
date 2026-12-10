"""검색기 2종(명세서 5.3절). 둘 다 search(query, doc_id=None) -> [{doc_id, text, score}] 최대 5건."""
from .common import SearchError


def get_retriever(name: str, corpus: str = "eval"):
    """name: 'autorag' 또는 'base_rag', corpus: 'eval' 또는 'demo'."""
    if name == "autorag":
        from .autorag import AutoRagRetriever
        return AutoRagRetriever(corpus)
    if name == "base_rag":
        from .base_rag import BaseRagRetriever
        return BaseRagRetriever(corpus)
    raise ValueError(f"알 수 없는 검색기: {name}")


__all__ = ["SearchError", "get_retriever"]
