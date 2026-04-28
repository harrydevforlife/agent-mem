import os
import json
from agent_memory.core.engine import LSMEngine

data_dir = "data/prod_memory_example"
print(f"--- Debugging storage in {data_dir} ---")

if os.path.exists(data_dir):
    files = os.listdir(data_dir)
    print(f"Files: {files}")
    
    for f in files:
        if f.endswith(".sst"):
            print(f"\nContent of {f}:")
            with open(os.path.join(data_dir, f), 'r') as sst:
                for line in sst:
                    print(f"  {line.strip()}")

engine = LSMEngine(data_dir)
print("\n--- Engine Scan ---")
count = 0
for key, val in engine.scan():
    print(f"  Key: {key}, Val: {val}")
    count += 1
print(f"Total items found in scan: {count}")
engine.close()
