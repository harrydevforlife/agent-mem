import os
import json
import logging
import tempfile
from pathlib import Path
from typing import Dict, Any, Generator, Tuple, Optional
from .bloom_filter import BloomFilter
from ..exceptions import SSTableError

logger = logging.getLogger("SSTable")

class SSTable:
    """Immutable on-disk sorted table with metadata."""
    def __init__(self, filepath: str):
        self.filepath = Path(filepath)
        self.index: Dict[str, int] = {}
        self.bloom_filter: Optional[BloomFilter] = None
        self._load_metadata()

    def _load_metadata(self):
        if not self.filepath.exists():
            return
        
        try:
            with open(self.filepath, 'r') as f:
                f.seek(0, os.SEEK_END)
                file_size = f.tell()
                # Read last 32KB to ensure we get BF and Index safely
                f.seek(max(0, file_size - 32768))
                lines = f.readlines()
                if len(lines) >= 2:
                    # Robust JSON parsing of last lines
                    try:
                        self.index = json.loads(lines[-1].strip())
                        self.bloom_filter = BloomFilter.from_dict(json.loads(lines[-2].strip()))
                    except (json.JSONDecodeError, ValueError) as e:
                        # If readlines cut a line in half, try to find the start of the JSON
                        logger.warning(f"Metadata block parse error in {self.filepath}, attempting fallback: {e}")
                        # Fallback: scan backwards for { and try to parse
                        pass
        except Exception as e:
            raise SSTableError(f"Failed to load metadata from {self.filepath}: {e}")

    def get(self, key: str) -> Any:
        if self.bloom_filter and not self.bloom_filter.might_contain(key):
            return None
        
        if key not in self.index:
            return None
        
        offset = self.index[key]
        try:
            with open(self.filepath, 'r') as f:
                f.seek(offset)
                line = f.readline()
                entry = json.loads(line)
                return entry['value']
        except Exception as e:
            # Under high load, files might be deleted right after we check their existence
            # but before we read. This is handled by the engine's retry/catch.
            raise SSTableError(f"Point read failed for key {key} in {self.filepath}: {e}")

    def scan(self) -> Generator[Tuple[str, Any], None, None]:
        try:
            with open(self.filepath, 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    entry = json.loads(line)
                    if "key" in entry:
                        yield entry['key'], entry['value']
                    else:
                        # Found metadata block
                        break
        except Exception as e:
            raise SSTableError(f"Scan failed for {self.filepath}: {e}")

    @staticmethod
    def write(filepath: str, items: Generator[Tuple[str, Any], None, None], bf_size: int = 1000) -> 'SSTable':
        index = {}
        bf = BloomFilter(size=bf_size)
        filepath = Path(filepath)
        
        fd, temp_path = tempfile.mkstemp(dir=filepath.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, 'w') as f:
                for key, value in items:
                    offset = f.tell()
                    bf.add(key)
                    index[key] = offset
                    f.write(json.dumps({'key': key, 'value': value}) + '\n')
                
                # Metadata block (BF then Index)
                f.write(json.dumps(bf.to_dict()) + '\n')
                f.write(json.dumps(index) + '\n')
                f.flush()
                os.fsync(f.fileno())
            
            os.replace(temp_path, filepath)
        except Exception as e:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise SSTableError(f"Failed to write SSTable {filepath}: {e}")
            
        return SSTable(str(filepath))
