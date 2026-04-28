import re
import json
import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger("MarkdownParser")

class MarkdownParser:
    """Robust parser for Markdown with YAML/JSON frontmatter."""
    
    @staticmethod
    def parse(content: str) -> Tuple[Dict[str, Any], str]:
        """Extract frontmatter and content."""
        metadata: Dict[str, Any] = {}
        body = content

        # 1. Standard --- frontmatter
        pattern = r'^---\s*\n(.*?)\n---\s*\n(.*)'
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            frontmatter = match.group(1).strip()
            body = match.group(2)
            metadata = MarkdownParser._parse_block(frontmatter)
        else:
            # 2. Code fence blocks
            fence_pattern = r'^```(?:yml|yaml|json)\s*\n(.*?)\n```\s*\n(.*)'
            match = re.search(fence_pattern, content, re.DOTALL)
            if match:
                frontmatter = match.group(1).strip()
                body = match.group(2)
                metadata = MarkdownParser._parse_block(frontmatter)
        
        return metadata, body

    @staticmethod
    def _parse_block(block: str) -> Dict[str, Any]:
        if block.startswith('{') and block.endswith('}'):
            try:
                return json.loads(block)
            except json.JSONDecodeError:
                pass
        
        metadata = {}
        for line in block.split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                metadata[k.strip()] = v.strip()
        return metadata
