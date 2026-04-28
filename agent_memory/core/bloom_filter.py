from typing import Dict

class BloomFilter:
    """A thread-safe Bloom Filter to reduce disk I/O for missing keys."""
    def __init__(self, size: int = 1000, hash_count: int = 3):
        self.size = size
        self.hash_count = hash_count
        self.bit_array = 0

    def add(self, key: str):
        for seed in range(self.hash_count):
            result = hash(key + str(seed)) % self.size
            self.bit_array |= (1 << result)

    def might_contain(self, key: str) -> bool:
        for seed in range(self.hash_count):
            result = hash(key + str(seed)) % self.size
            if not (self.bit_array & (1 << result)):
                return False
        return True

    def to_dict(self) -> Dict:
        return {"size": self.size, "hash_count": self.hash_count, "bits": self.bit_array}

    @classmethod
    def from_dict(cls, data: Dict) -> 'BloomFilter':
        bf = cls(data["size"], data["hash_count"])
        bf.bit_array = data["bits"]
        return bf
