class AgentMemoryError(Exception):
    """Base exception for all agent memory errors."""
    pass

class StorageError(AgentMemoryError):
    """Raised when a storage-level operation fails."""
    pass

class WALError(StorageError):
    """Raised when WAL operations fail."""
    pass

class SSTableError(StorageError):
    """Raised when SSTable operations fail."""
    pass

class CompactionError(AgentMemoryError):
    """Raised when background compaction fails."""
    pass

class AIError(AgentMemoryError):
    """Raised when semantic operations fail."""
    pass

class LockError(StorageError):
    """Raised when the data directory is already in use by another process."""
    pass
