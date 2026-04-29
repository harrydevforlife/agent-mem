import os
import json
import logging
from typing import List
from openai import OpenAI
from agent_memory import AgentMemory, Config, SemanticCompactor

# Configuration

MODEL = "mistral-large-2411"

# Configure logging
logging.basicConfig(level=logging.ERROR)

def run_self_sync_agent():
    # 1. Setup Persistent Memory
    config = Config()
    config.lsm.data_dir = "data/agent_sync_demo"
    # Set low threshold to see background semantic compaction in logs if we enabled them
    config.lsm.memtable_threshold = 5 
    
    compactor = SemanticCompactor()
    memory = AgentMemory(config=config, compactor=compactor)
    
    client = OpenAI()

    def store_memory(key: str, content: str):
        """Store a structured fact or observation for long-term recall."""
        memory.put(key, content)
        return f"Successfully synced to long-term memory: {key}"

    def search_memory(query: str):
        """Search long-term memory for relevant facts."""
        results = memory.search(query=query)
        if not results:
            return "No matching memories found."
        return "\n---\n".join([f"Key: {k}\n{v['raw']}" for k, v in results])

    tools = [
        {
            "type": "function",
            "function": {
                "name": "store_memory",
                "description": "Sync important information to long-term storage.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "key": {"type": "string", "description": "Hierarchical key, e.g. 'user/profile/bio'"},
                        "content": {"type": "string", "description": "Markdown with optional frontmatter."}
                    },
                    "required": ["key", "content"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_memory",
                "description": "Retrieve information from long-term storage.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"}
                    },
                    "required": ["query"]
                }
            }
        }
    ]

    system_prompt = """
You are an autonomous agent with a long-term memory system.
Your goal is to be helpful and maintain an accurate, high-density memory of the user.

CRITICAL INSTRUCTION:
After every few turns, or when you learn something significant, you MUST call 'store_memory' to sync those facts to your long-term storage.
Always use structured Markdown with YAML frontmatter for memories.
    """

    messages = [{"role": "system", "content": system_prompt}]

    def chat(user_input):
        messages.append({"role": "user", "content": user_input})
        
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools
        )
        
        msg = response.choices[0].message
        if msg.tool_calls:
            messages.append(msg)
            for tool_call in msg.tool_calls:
                name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                print(f"\n>> [SYNCING] Agent calling {name}: {args.get('key', '')}")
                
                if name == "store_memory":
                    result = store_memory(**args)
                else:
                    result = search_memory(**args)
                    
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": name,
                    "content": result
                })
            
            # Final response
            final_res = client.chat.completions.create(model=MODEL, messages=messages)
            print(f"Agent: {final_res.choices[0].message.content}")
        else:
            print(f"Agent: {msg.content}")

    try:
        print("--- Session 1: Onboarding ---")
        chat("Hi, I'm Alex. I'm a software architect based in London. I prefer Go for backend work but I'm learning Rust. I hate dark mode in editors.")
        
        print("\n--- Session 2: Proactive Sync Check ---")
        chat("Do you remember where I live and what I think about editor themes?")
        
        print("\n--- Session 3: Semantic Evolution ---")
        chat("Actually, I just moved to Tokyo, and I've decided Rust is my new favorite. Forget about Go.")
        
        print("\n--- Session 4: Final Long-Term Recall ---")
        # Give it a moment for background compaction if it happened
        import time
        time.sleep(2)
        chat("What is my current profile summary according to your long-term memory?")
        
    finally:
        memory.close()

if __name__ == "__main__":
    run_self_sync_agent()
