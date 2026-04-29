# Architecture Draft: Semantic Background Compaction

## Objective
Evolve the LSM-based Agent Memory from a simple storage engine into a "thinking" system. We will introduce an asynchronous background compaction process that uses an LLM to semantically consolidate, merge, and abstract related memories, mimicking human memory consolidation.

## Background & Motivation
In our current implementation, compaction is a synchronous, mechanical process (keeping the newest key and dropping the rest) that blocks the main thread. By moving compaction to the background and introducing an AI step, we achieve two massive benefits:
1.  **Zero Write Latency**: The agent's `put()` operations remain lightning fast because they only write to the MemTable/WAL and occasionally flush to disk.
2.  **High-Density Memory**: Instead of losing historical context by simply overwriting old keys, the AI can read the history of a key and synthesize a unified, updated memory (e.g., "User changed preference from X to Y because of Z").

## Proposed Architecture

### 1. The Core Engine (`LSMEngine`)
*   **Decoupled Compaction**: The `_flush()` method will no longer call `_compact()`. It will simply create a new Level 0 (L0) SSTable and signal the background worker.
*   **Atomic State Swapping**: Uses the Read-Copy-Update (RCU) pattern. The engine maintains a list of active SSTables. When compaction finishes, it atomically updates this list, ensuring read operations never see a partial state or locked files.

### 2. The Background Daemon (`CompactionWorker`)
*   Runs as a daemon `Thread` (sharing memory for easy state swapping) alongside the main agent process.
*   **Trigger**: Wakes up when the number of L0 SSTables exceeds a threshold (e.g., 4).
*   **Task**: Gathers the files, groups overlapping keys, and prepares batches of data for consolidation.

### 3. The AI Consolidator (`SemanticCompactor`)
*   This is the "Brain" of the compaction process.
*   When the worker finds multiple versions of a key (e.g., three updates to `agent/task/1`), it sends them to the `SemanticCompactor`.
*   **LLM Prompt Injection**: The compactor uses a structured prompt: *"You are an expert memory consolidator. Here are chronological observations about [Key]. Synthesize them into a single, comprehensive Markdown document. Discard redundant noise but retain all critical facts."*
*   **Output**: A newly generated Markdown string (with updated frontmatter) that becomes the single value for that key in the new, compacted SSTable.

### 4. Concurrency & Safety
*   **Readers**: `get()` and `scan()` operations hold a reference to the `sstables` list at the moment they start. They can read safely even if compaction is running.
*   **File Deletion**: After the `CompactionWorker` generates the new `compacted.sst` and the `LSMEngine` updates its internal list, the old SSTable files are safely marked for deletion (using a garbage collection queue to ensure no active readers are using them).

## Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Agent
    participant Engine as LSMEngine (Main Thread)
    participant Worker as CompactionWorker (Background Thread)
    participant Compactor as SemanticCompactor (AI Integration)
    participant Disk as File System (SSTables)

    %% Normal Write Operations
    Agent->>Engine: put("task/1", "Started task...")
    Engine->>Engine: write to MemTable & WAL
    Engine-->>Agent: success (instant)
    
    Agent->>Engine: put("task/1", "Encountered bug...")
    Engine->>Engine: write to MemTable & WAL
    
    %% Flush Threshold Reached
    Note over Engine: MemTable Threshold Reached
    Engine->>Disk: _flush() -> write "table_1.sst"
    Engine->>Engine: Append table_1.sst to active list
    
    %% Compaction Triggered
    Note over Engine, Worker: L0 SSTable limit reached (e.g., 4 files)
    Engine->>Worker: signal_compaction()
    Engine-->>Agent: success (instant)
    
    %% Background Compaction Process
    activate Worker
    Note over Worker: Runs completely asynchronously
    Worker->>Disk: Read all overlapping SSTables
    Disk-->>Worker: Return multiple versions of "task/1"
    
    %% Semantic Consolidation
    Worker->>Compactor: consolidate([v1, v2, v3])
    activate Compactor
    Note over Compactor: Calls Mistral/OpenAI API
    Compactor-->>Worker: Return unified Markdown string
    deactivate Compactor
    
    %% Writing the new SSTable
    Worker->>Disk: write "compacted_X.sst" with unified data
    
    %% Atomic Swap (Read-Copy-Update)
    Worker->>Engine: update_sstable_list([compacted_X.sst])
    Note over Engine: Atomic pointer swap.<br/>Reads are never blocked.
    
    %% Garbage Collection
    Worker->>Disk: Safe delete old SSTables (table_1.sst, etc.)
    deactivate Worker
    
    %% Future Read
    Agent->>Engine: get("task/1")
    Engine->>Disk: Read from compacted_X.sst
    Disk-->>Engine: Unified Memory
    Engine-->>Agent: "Started task, but encountered bug..."
```

## Implementation Phases
1.  **Phase 1: Asynchronous Compactor Thread**: Move the existing mechanical compaction into a background thread. Implement atomic `sstables` list swapping and safe file deletion.
2.  **Phase 2: The LLM Compactor**: Build the `SemanticCompactor` class that takes a list of historical payloads for a key and uses the OpenAI/Mistral SDK to generate a consolidated payload.
3.  **Phase 3: Integration**: Connect the Compactor to the background compaction loop. Define the prompts and error-handling logic (e.g., fallback to mechanical keep-newest if the API fails).

## Trade-offs & Considerations
*   **API Cost/Rate Limits**: Semantic compaction calls the LLM API. We must process in batches, respect rate limits, and perhaps only semantically compact specific high-value keys while mechanically compacting others.
*   **Eventual Consistency**: The read path might return the "unconsolidated" history (multiple raw observations) until the background thread finishes its work. The `AgentMemory.get()` logic must handle assembling the history if a semantic merge hasn't happened yet.
