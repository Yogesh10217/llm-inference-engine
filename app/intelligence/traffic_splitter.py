import hashlib

class TrafficSplitter:
    """
    Deterministic hashing utility for sticky A/B test and Canary assignments.
    """

    @staticmethod
    def get_bucket(key: str, buckets: int = 100) -> int:
        """
        Hashes a string key into a deterministic bucket from 0 to buckets-1.
        """
        hash_val = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        return hash_val % buckets

    @staticmethod
    def is_in_rollout(key: str, rollout_percentage: int) -> bool:
        """
        Returns True if the key falls into the specified rollout percentage.
        Percentage should be between 0 and 100.
        """
        if rollout_percentage <= 0:
            return False
        if rollout_percentage >= 100:
            return True
        return TrafficSplitter.get_bucket(key) < rollout_percentage
