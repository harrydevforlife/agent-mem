import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from engine import LSMEngine
import shutil

def test_durability():
    data_dir = 'test_data'
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
    
    # Write some data
    engine = LSMEngine(data_dir)
    engine.put('a', 'apple')
    engine.put('b', 'banana')
    assert engine.get('a') == 'apple'
    
    # Simulate "crash" by creating a new engine instance without clearing WAL
    engine2 = LSMEngine(data_dir)
    assert engine2.get('a') == 'apple'
    assert engine2.get('b') == 'banana'
    print("Durability test passed!")

def test_ordering():
    data_dir = 'test_data_ordering'
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        
    engine = LSMEngine(data_dir)
    engine.put('z', 'zebra')
    engine.put('a', 'ant')
    engine.put('m', 'monkey')
    
    keys = [k for k, v in engine.memtable.items()]
    assert keys == ['a', 'm', 'z']
    print("Ordering test passed!")

def test_flush():
    data_dir = 'test_data_flush'
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        
    # Threshold is 5. We will write 6 items to trigger 1 flush and have 1 in memtable.
    engine = LSMEngine(data_dir, memtable_threshold=5)
    for i in range(6):
        engine.put(f'key_{i}', f'val_{i}')
    
    # Check that SSTable was created
    sst_files = [f for f in os.listdir(data_dir) if f.endswith('.sst')]
    assert len(sst_files) == 1
    
    # Check retrieval from SSTable (key_0 to key_4)
    assert engine.get('key_0') == 'val_0'
    # Check retrieval from MemTable (key_5)
    assert engine.get('key_5') == 'val_5'
    
    # Test persistence across restarts
    engine2 = LSMEngine(data_dir, memtable_threshold=5)
    assert engine2.get('key_0') == 'val_0'
    assert engine2.get('key_5') == 'val_5'
    print("Flush test passed!")

def test_compaction():
    data_dir = 'test_data_compaction'
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        
    engine = LSMEngine(data_dir, memtable_threshold=2)
    
    # Write many items to trigger multiple flushes and finally a compaction
    # table 1: k1, k2
    engine.put('k1', 'v1')
    engine.put('k2', 'v2')
    # table 2: k3, k4
    engine.put('k3', 'v3')
    engine.put('k4', 'v4')
    # table 3: k5, k6
    engine.put('k5', 'v5')
    engine.put('k6', 'v6')
    # table 4: k7, k8 -> Trigger compaction of all 4 tables
    engine.put('k7', 'v8')
    engine.put('k8', 'v8')
    
    # Wait for background compaction to finish
    import time
    max_wait = 5
    start_time = time.time()
    while len(engine.sstables) > 1 and time.time() - start_time < max_wait:
        time.sleep(0.1)
    
    # After compaction, there should be only 1 SSTable
    assert len(engine.sstables) == 1
    assert engine.get('k1') == 'v1'
    assert engine.get('k8') == 'v8'
    
    # Test tombstones
    engine.delete('k1')
    assert engine.get('k1') is None
    
    # Trigger another flush to move tombstone to disk
    engine.put('k9', 'v9')
    engine.put('k10', 'v10')
    
    assert engine.get('k1') is None
    print("Compaction test passed!")

if __name__ == "__main__":
    test_durability()
    test_ordering()
    test_flush()
    test_compaction()
