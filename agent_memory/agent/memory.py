import logging
from typing import Dict, List, Optional, Any, Tuple, Callable, Union, Set
from ..core.engine import LSMEngine
from .parser import MarkdownParser
from ..config import Config

logger = logging.getLogger("AgentMemory")

class AgentMemory:
    """High-level Agent Memory interface."""
    def __init__(self, config: Optional[Config] = None, compactor: Optional[Any] = None):
        self.config = config or Config()
        self.engine = LSMEngine(
            data_dir=self.config.lsm.data_dir,
            memtable_threshold=self.config.lsm.memtable_threshold,
            compaction_threshold=self.config.lsm.compaction_threshold,
            compactor=compactor,
            payload_parser=MarkdownParser.parse
        )

    def put(self, key: str, markdown_content: str):
        metadata, body = MarkdownParser.parse(markdown_content)
        payload = {
            'metadata': metadata,
            'content': body,
            'raw': markdown_content
        }
        self.engine.put(key, payload)

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        return self.engine.get(key)

    def delete(self, key: str):
        self.engine.put(key, None)

    def search(self, 
               query: Optional[str] = None, 
               tags: Optional[Union[str, List[str]]] = None, 
               metadata_filter: Optional[Callable[[Dict[str, Any]], bool]] = None) -> List[Tuple[str, Dict[str, Any]]]:
        results: List[Tuple[str, Dict[str, Any]]] = []
        query_keywords = query.lower().split() if query else []
        
        target_tags: Set[str] = set()
        if tags:
            if isinstance(tags, str):
                target_tags = {t.strip() for t in tags.split(',')}
            else:
                target_tags = set(tags)

        logger.info(f"Searching with query_keywords={query_keywords}, target_tags={target_tags}")
        
        for key, payload in self.engine.scan():
            metadata = payload.get('metadata', {})
            content = payload.get('content', '')
            content_lower = content.lower()
            
            logger.debug(f"Checking key={key}, content_lower={content_lower}")
            
            # 1. Query matching
            if query_keywords:
                match_query = all(kw in content_lower for kw in query_keywords)
                if not match_query:
                    logger.debug(f"  Query mismatch for {key}")
                    continue
            
            # 2. Tag matching
            if target_tags:
                doc_tags_raw = metadata.get('tags', '')
                if isinstance(doc_tags_raw, str):
                    doc_tags = {t.strip() for t in doc_tags_raw.split(',')}
                elif isinstance(doc_tags_raw, list):
                    doc_tags = set(doc_tags_raw)
                else:
                    doc_tags = set()
                
                if not any(tag in doc_tags for tag in target_tags):
                    logger.debug(f"  Tag mismatch for {key}. Doc tags: {doc_tags}")
                    continue
            
            # 3. Custom filter
            if metadata_filter and not metadata_filter(metadata):
                logger.debug(f"  Custom filter mismatch for {key}")
                continue
            
            logger.info(f"  Match found: {key}")
            results.append((key, payload))
                
        return results

    def close(self):
        self.engine.close()
