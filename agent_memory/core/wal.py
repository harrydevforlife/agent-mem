import os
import json
import logging
from typing import List, Dict, Any
from ..exceptions import WALError

logger = logging.getLogger("WAL")

class WAL:
    """Write-Ahead Log with explicit fsync for durability."""
    def __init__(self, filepath: str):
        self.filepath = filepath

    def append(self, key: str, value: Any):
        try:
            with open(self.filepath, 'a') as f:
                f.write(json.dumps({'key': key, 'value': value}) + '\n')
                f.flush()
                os.fsync(f.fileno()) # Ensure it hits physical disk
        except Exception as e:
            raise WALError(f"Failed to write to WAL: {e}")

    def recover(self) -> List[Dict]:
        recovered_data = []
        if not os.path.exists(self.filepath):
            return recovered_data
        
        try:
            with open(self.filepath, 'r') as f:
                for line in f:
                    if line.strip():
                        recovered_data.append(json.loads(line))
        except Exception as e:
            logger.warning(f"WAL recovery encountered an error (partial recovery possible): {e}")
        return recovered_data

    def clear(self):
        if os.path.exists(self.filepath):
            try:
                os.remove(self.filepath)
            except OSError as e:
                logger.error(f"Failed to remove WAL file: {e}")
