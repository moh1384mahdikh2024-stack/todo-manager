import hashlib
import json

class CacheKeyGenerator:
    @staticmethod
    def generate(namespace, scope, version, action, identifier="all", fingerprint=None):
        parts = [namespace, scope, f"v{version}", action, identifier,]
        if fingerprint:
            parts.append(fingerprint)
        return ":".join(map(str, parts))


def generate_fingerprint(params):
    normalized_params = sorted(params.lists())

    raw_data = json.dumps(
        normalized_params,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(raw_data.encode()).hexdigest()