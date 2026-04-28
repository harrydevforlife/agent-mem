import os
import time
import logging
import threading
import queue
from pathlib import Path
from bisect import bisect_left
from typing import Dict, List, Optional, Any, Generator, Tuple, Set, Callable

from .wal import WAL
from .sstable import SSTable
from ..exceptions import StorageError, CompactionError, LockError

logger = logging.getLogger("LSMEngine")

class MemTable:
    """A sorted in-memory buffer for writes."""
    def __init__(self):
        self.data: Dict[str, Any] = {}
        self._sorted_keys: List[str] = []

    def put(self, key: str, value: Any):
        if key not in self.data:
            idx = bisect_left(self._sorted_keys, key)
            self._sorted_keys.insert(idx, key)
        self.data[key] = value

    def get(self, key: str) -> Any:
        return self.data.get(key)

    def size(self) -> int:
        return len(self.data)

    def items(self) -> Generator[Tuple[str, Any], None, None]:
        for key in self._sorted_keys:
            yield key, self.data[key]

    def clear(self):
        self.data.clear()
        self._sorted_keys.clear()

class LSMEngine:
    def __init__(self, 
                 data_dir: str, 
                 memtable_threshold: int = 100,
                 compaction_threshold: int = 4,
                 reducer: Optional[Any] = None,
                 payload_parser: Optional[Callable[[str], Tuple[Dict, str]]] = None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self._lock_path = self.data_dir / "LOCK"
        self._acquire_lock()
        
        self.wal = WAL(str(self.data_dir / "wal.log"))
        self.memtable = MemTable()
        self.sstables: List[SSTable] = []
        
        self.memtable_threshold = memtable_threshold
        self.compaction_threshold = compaction_threshold
        self.reducer = reducer
        self.payload_parser = payload_parser
        
        self._lock = threading.Lock()
        self._compaction_queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._gc_files: List[Path] = []
        
        self._load_sstables()
        self._recover()
        
        self._compactor_thread = threading.Thread(target=self._compaction_worker, daemon=True)
        self._compactor_thread.start()

    def _acquire_lock(self):
        if self._lock_path.exists():
            # In a real production system, we'd check if the PID is still alive
            # For now, we'll just check for the file's existence
            raise LockError(f"Data directory {self.data_dir} is locked by another process.")
        self._lock_path.write_text(str(os.getpid()))

    def _release_lock(self):
        if self._lock_path.exists():
            self._lock_path.unlink()

    def _load_sstables(self):
        files = sorted([f for f in os.listdir(self.data_dir) if f.endswith('.sst')], reverse=True)
        with self._lock:
            self.sstables = [SSTable(str(self.data_dir / f)) for f in files]

    def _recover(self):
        for entry in self.wal.recover():
            self.memtable.put(entry['key'], entry['value'])
        logger.info(f"Recovered {self.memtable.size()} items from WAL.")

    def put(self, key: str, value: Any):
        self.wal.append(key, value)
        self.memtable.put(key, value)
        
        if self.memtable.size() >= self.memtable_threshold:
            self._flush()

    def get(self, key: str) -> Any:
        if key in self.memtable.data:
            return self.memtable.get(key)
            
        with self._lock:
            current_sstables = list(self.sstables)
            # Reference counting or simple snapshotting
            # For this version, we'll keep the list and rely on the fact 
            # that we won't delete files immediately if possible.
            
        for sst in current_sstables:
            if key in sst.index:
                try:
                    val = sst.get(key)
                    return val
                except (SSTableError, FileNotFoundError) as e:
                    # If file was deleted by compactor just now, skip it
                    logger.warning(f"SSTable disappeared during read: {e}")
                    continue
        return None

    def scan(self) -> Generator[Tuple[str, Any], None, None]:
        seen_keys: Set[str] = set()
        
        for key, value in self.memtable.items():
            if key not in seen_keys:
                seen_keys.add(key)
                if value is not None:
                    yield key, value
        
        with self._lock:
            current_sstables = list(self.sstables)

        for sst in current_sstables:
            try:
                for key, value in sst.scan():
                    if key not in seen_keys:
                        seen_keys.add(key)
                        if value is not None:
                            yield key, value
            except (SSTableError, FileNotFoundError) as e:
                logger.warning(f"SSTable disappeared during scan: {e}")
                continue

    def _flush(self):
        sst_filename = f"table_{int(time.time() * 1000)}.sst"
        sst_path = self.data_dir / sst_filename
        
        logger.info(f"Flushing MemTable to {sst_filename}")
        new_sst = SSTable.write(str(sst_path), self.memtable.items())
        
        with self._lock:
            self.sstables.insert(0, new_sst)
        
        self.memtable.clear()
        self.wal.clear()
        
        if len(self.sstables) >= self.compaction_threshold:
            self._compaction_queue.put(True)

    def _compaction_worker(self):
        while not self._stop_event.is_set():
            try:
                self._compaction_queue.get(timeout=1)
                self._compact()
                self._compaction_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Compaction worker error: {e}")

    def _compact(self):
        with self._lock:
            if len(self.sstables) < self.compaction_threshold:
                return
            sstables_to_compact = list(self.sstables)
            
        logger.info(f"Starting background compaction of {len(sstables_to_compact)} tables...")
        
        key_history: Dict[str, List[Any]] = {}
        for sst in reversed(sstables_to_compact):
            for key, value in sst.scan():
                if key not in key_history:
                    key_history[key] = []
                key_history[key].append(value)
        
        final_data: Dict[str, Any] = {}
        for key, versions in key_history.items():
            valid_versions = [v for v in versions if v is not None]
            if not valid_versions:
                continue
            
            if self.reducer and len(valid_versions) > 1:
                try:
                    consolidated = self.reducer.consolidate(key, valid_versions)
                    if isinstance(consolidated, str) and self.payload_parser:
                        metadata, body = self.payload_parser(consolidated)
                        final_data[key] = {'metadata': metadata, 'content': body, 'raw': consolidated}
                    else:
                        final_data[key] = consolidated
                except Exception as e:
                    logger.error(f"Semantic consolidation failed for {key}, falling back: {e}")
                    final_data[key] = valid_versions[-1]
            else:
                final_data[key] = valid_versions[-1]

        sst_filename = f"compacted_{int(time.time() * 1000)}.sst"
        sst_path = self.data_dir / sst_filename
        
        new_sst = SSTable.write(str(sst_path), iter(sorted(final_data.items())))
        
        with self._lock:
            self.sstables = [new_sst]
            if not hasattr(self, '_gc_files'):
                self._gc_files = []
            self._gc_files.extend([sst.filepath for sst in sstables_to_compact])
        
        logger.info(f"Compaction complete: {sst_filename}. {len(self._gc_files)} files pending GC.")

    def close(self):
        self._stop_event.set()
        if self._compactor_thread.is_alive():
            self._compactor_thread.join()
        
        # Final cleanup
        if hasattr(self, '_gc_files'):
            for path in self._gc_files:
                try:
                    if path.exists():
                        path.unlink()
                except Exception as e:
                    logger.error(f"Cleanup failed for {path}: {e}")
                
        self._release_lock()
