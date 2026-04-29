import os
import json
import logging
from openai import OpenAI
from agent_memory import AgentMemory, Config, SemanticCompactor

# Configuration

MODEL = "mistral-large-2411"

logging.basicConfig(level=logging.ERROR)

def run_session_4_recall():
    config = Config()
    config.lsm.data_dir = "data/agent_sync_demo"
    memory = AgentMemory(config=config, compactor=SemanticCompactor())
    
    client = OpenAI()

    def search_memory(query: str):
        results = memory.search(query=query)
        if not results: return "No matching memories found."
        return "\n---\n".join([f"Key: {k}\n{v['raw']}" for k, v in results])

    tools = [
        {
            "type": "function",
            "function": {
                "name": "search_memory",
                "description": "Retrieve information from long-term storage.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"]
                }
            }
        }
    ]

    print("--- Session 4: Persistence Recovery ---")
    messages = [
        {"role": "system", "content": "You are an autonomous agent with a long-term memory system. Search your memory to answer the user."},
        {"role": "user", "content": "What is my current profile summary (location, languages)? Search your memory for 'profile' or 'bio'."}
    ]

    response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
    msg = response.choices[0].message
    if msg.tool_calls:
        messages.append(msg)
        for tool_call in msg.tool_calls:
            args = json.loads(tool_call.function.arguments)
            print(f">> Agent searching for: {args.get('query')}")
            result = search_memory(**args)
            messages.append({"role": "tool", "tool_call_id": tool_call.id, "name": tool_call.function.name, "content": result})
        
        final_res = client.chat.completions.create(model=MODEL, messages=messages)
        print(f"Agent: {final_res.choices[0].message.content}")

    memory.close()

if __name__ == "__main__":
    run_session_4_recall()
