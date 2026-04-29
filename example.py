import logging
import os
from agent_memory import AgentMemory, Config, SemanticCompactor
import time
# Configuration

# Configure logging
logging.basicConfig(level=logging.INFO)

def run_production_example():
    # 1. Setup Configuration
    config = Config()
    config.lsm.data_dir = "data/prod_memory_example"
    config.lsm.memtable_threshold = 10 # Higher to keep in memory for this example
    
    # 2. Initialize with AI Compactor (optional)
    compactor = SemanticCompactor()
    memory = AgentMemory(config=config, compactor=compactor)
    
    try:
        # 3. Store memories with UNIQUE keys
        memory.put("fact/user/interests", "---\ntags: personal\n---\nUser likes sci-fi movies.")
        memory.put("fact/user/location", "---\ntags: personal\n---\nUser is from Mars.")
        
        # 4. Search
        print("--- Searching for 'sci-fi' ---")
        results = memory.search(query="sci-fi")
        for key, val in results:
            print(f"Found: {key} -> {val['metadata']}")
            print("val:", val)
            
        # 5. Retrieval
        print("\n--- Retrieving specific key ---")
        user_interest = memory.get("fact/user/interests")
        if user_interest:
            print(f"Retrieved: {user_interest['content']}")

    finally:
        # 6. Graceful Shutdown
        memory.close()

def run_interactive_example():

    config = Config()
    config.lsm.data_dir = "data/prod_memory_example"
    config.lsm.memtable_threshold = 10 # Higher to keep in memory for this example
    compactor = SemanticCompactor()
    memory = AgentMemory(config=config, compactor=compactor)

    while True:
        time.sleep(1)
        print("---  ---")
        input_query = input("Enter a command: ")
        if input_query == "exit":
            break
        elif input_query == "get":
            input_query = input("Enter a key: ")
            print(f"--- Retrieving key '{input_query}' ---")
            result = memory.get(input_query)
            if result:
                print(f"Retrieved: {result['content']}")
            else:
                print("Key not found!")
        elif input_query == "put":
            input_key = input("Enter a key: ")
            input_content = input("Enter a content: ")
            print("--- Putting key 'input_key' with content 'input_content' ---")
            memory.put(input_key, input_content)
        elif input_query == "delete":
            input_key = input("Enter a key: ")
            print("--- Deleting key 'input_key' ---")
            memory.delete(input_key)
        else:
            print("Invalid command!")
            

if __name__ == "__main__":
    run_production_example()
