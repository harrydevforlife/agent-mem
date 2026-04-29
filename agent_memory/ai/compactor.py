import logging
from typing import List, Dict, Any, Optional
from openai import OpenAI
from ..config import AIConfig

logger = logging.getLogger("SemanticCompactor")

class SemanticCompactor:
    """Uses an LLM to consolidate multiple versions of a memory into one."""
    def __init__(self, config: Optional[AIConfig] = None):
        self.config = config or AIConfig()
        self.client = OpenAI(
            api_key=self.config.api_key,
            base_url=self.config.base_url
        )

    def consolidate(self, key: str, versions: List[Dict[str, Any]]) -> Optional[str]:
        if not versions:
            return None
        if len(versions) == 1:
            return versions[0].get('raw')

        history = [f"Observation {i+1}:\n{v['raw']}" for i, v in enumerate(versions)]
        
        prompt = f"""
Synthesize the following observations for '{key}' into a single Markdown document with frontmatter.
Discard noise, keep all unique facts.

{chr(10).join(history)}
"""
        try:
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {"role": "system", "content": "You are a professional memory consolidation engine."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"AI consolidation failed: {e}")
            return versions[-1].get('raw')
