import os
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class LSMConfig:
    data_dir: str = "memory_data"
    memtable_threshold: int = 100
    compaction_threshold: int = 4
    bloom_filter_size: int = 1000
    bloom_filter_hashes: int = 3
    
@dataclass
class AIConfig:
    model: str = os.getenv("AGENT_MEMORY_MODEL", "mistral-large-2411")
    base_url: Optional[str] = os.getenv("OPENAI_BASE_URL", "https://api.mistral.ai/v1")
    api_key: Optional[str] = os.getenv("OPENAI_API_KEY")

@dataclass
class Config:
    lsm: LSMConfig = field(default_factory=LSMConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    log_level: str = "INFO"
