import logging
import os
from typing import Optional
from mcp.server.fastmcp import FastMCP
from agent_memory import AgentMemory, Config, SemanticCompactor

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent-memory-mcp")

# Initialize FastMCP
mcp = FastMCP("Agent Memory")

# We'll initialize memory lazily or on startup
_memory_instance: Optional[AgentMemory] = None

def get_memory() -> AgentMemory:
    global _memory_instance
    if _memory_instance is None:
        config = Config()
        # You can customize the data directory via env var
        data_dir = os.environ.get("AGENT_MEMORY_DIR", "data/claude_memory")
        config.lsm.data_dir = data_dir
        
        # Initialize with Semantic Compactor
        compactor = SemanticCompactor()
        _memory_instance = AgentMemory(config=config, compactor=compactor)
        logger.info(f"Initialized AgentMemory at {data_dir}")
    return _memory_instance

@mcp.tool()
def store_memory(key: str, content: str) -> str:
    """
    Store a structured fact, observation, or preference for long-term recall.
    
    Args:
        key: A hierarchical key (e.g., 'user/preferences/rust').
        content: The memory content, preferably in Markdown with YAML frontmatter.
    """
    memory = get_memory()
    memory.put(key, content)
    return f"Memory stored successfully under key: {key}"

@mcp.tool()
def search_memory(query: str) -> str:
    """
    Search long-term memory for relevant facts or historical context.
    
    Args:
        query: The search terms or keywords.
    """
    memory = get_memory()
    results = memory.search(query=query)
    if not results:
        return "No matching memories found."
    
    formatted_results = []
    for k, v in results:
        formatted_results.append(f"--- Key: {k} ---\n{v.get('raw', '')}")
    
    return "\n\n".join(formatted_results)

@mcp.tool()
def get_memory_by_key(key: str) -> str:
    """
    Retrieve the specific content associated with a memory key.
    
    Args:
        key: The exact key to look up.
    """
    memory = get_memory()
    result = memory.get(key)
    if not result:
        return f"No memory found for key: {key}"
    return result.get('raw', '')

def main():
    mcp.run()

if __name__ == "__main__":
    main()
