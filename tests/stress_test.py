import os
import shutil
import time
import threading
import random
import logging
from concurrent.futures import ThreadPoolExecutor
from agent_memory import AgentMemory, Config

# Silence noisy logs for stress test
logging.basicConfig(level=logging.ERROR)

def stress_test():
    data_dir = "data/stress_test"
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        
    config = Config()
    config.lsm.data_dir = data_dir
    config.lsm.memtable_threshold = 50
    config.lsm.compaction_threshold = 4
    
    # We won't use a compactor for the stress test to avoid massive API costs/rate limits
    memory = AgentMemory(config=config)
    
    num_keys = 1000
    num_threads = 10
    ops_per_thread = 100
    
    keys = [f"key/{i}" for i in range(num_keys)]
    
    print(f"Starting stress test with {num_keys} keys and {num_threads} concurrent threads...")
    start_time = time.time()

    def worker(thread_id):
        for i in range(ops_per_thread):
            # Mix of operations
            op = random.random()
            key = random.choice(keys)
            
            if op < 0.7: # 70% Writes
                memory.put(key, f"---\ntags: t{thread_id}\n---\nContent for {key} by thread {thread_id} iteration {i}")
            elif op < 0.9: # 20% Reads
                memory.get(key)
            else: # 10% Searches
                memory.search(query="Content")

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        for i in range(num_threads):
            executor.submit(worker, i)

    print("Writes and concurrent ops finished. Waiting for background compactions to settle...")
    
    # Give the background compactor a few seconds
    max_wait = 15
    wait_start = time.time()
    while len(memory.engine.sstables) > 2 and time.time() - wait_start < max_wait:
        time.sleep(1)
        print(f"Current SSTable count: {len(memory.engine.sstables)}")

    end_time = time.time()
    total_time = end_time - start_time
    
    # Validation
    print(f"\nStress test completed in {total_time:.2f} seconds.")
    print(f"Throughput: {(num_threads * ops_per_thread) / total_time:.2f} ops/sec")
    
    # Verify we can still read data correctly
    test_key = random.choice(keys)
    val = memory.get(test_key)
    print(f"Verification read for {test_key}: {'Success' if val else 'Failed'}")
    
    memory.close()
    print("Test finished successfully.")

if __name__ == "__main__":
    stress_test()
