import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from memory import AgentMemory
import shutil

def test_agent_memory():
    data_dir = 'test_agent_memory_data'
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        
    mem = AgentMemory(data_dir, memtable_threshold=2)
    
    # Put multiple docs
    mem.put('task/1', "---\ntags: urgent\n---\nTask 1 content")
    mem.put('task/2', "---\ntags: minor\n---\nTask 2 content")
    mem.put('note/1', "---\ntags: minor\n---\nNote 1 content")
    
    # Test retrieval
    assert mem.get('task/1')['metadata']['tags'] == 'urgent'
    
    # Test content search
    content_search = mem.search(query="Note 1")
    assert len(content_search) == 1
    assert content_search[0][0] == 'note/1'
    
    # Test tag search
    urgent_docs = mem.search(tags="urgent")
    assert len(urgent_docs) == 1
    
    # Test combined search
    combined = mem.search(query="Task", tags="minor")
    assert len(combined) == 1
    assert combined[0][0] == 'task/2'
    
    # Test deletion
    mem.delete('task/1')
    assert mem.get('task/1') is None
    
    # Verify search after deletion
    all_docs = mem.search()
    assert len(all_docs) == 2
    print("AgentMemory tests passed!")

if __name__ == "__main__":
    test_agent_memory()
