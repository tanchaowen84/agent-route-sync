"""Read-only check of the rolling public manifest and index. No client or cache access."""
from datetime import datetime, timezone
import hashlib
import http.client
import json
import sys

from sync_rules import BASE, get, publication_state, validate_index, validate_manifest


def inspect_release(fetch=get, now=None):
    manifest = json.loads(fetch(BASE + 'release/manifest.json'))
    published = validate_manifest(manifest)
    raw = fetch(BASE + 'release/index.json')
    if hashlib.sha256(raw).hexdigest() != manifest['files'].get('index.json'):
        raise ValueError('rolling_index_digest_mismatch')
    validate_index(raw, manifest)
    age = ((now or datetime.now(timezone.utc)) - published).total_seconds()
    return {'status': publication_state(age), 'generated_at_utc': published.isoformat(),
            'age_seconds': round(age), 'index_sha256': manifest['files']['index.json']}


def main():
    try:
        result = inspect_release()
    except (OSError, ValueError, TypeError, http.client.HTTPException) as exc:
        print(json.dumps({'status': 'unverified', 'reason': str(exc)}))
        return 2
    print(json.dumps(result))
    return 0 if result['status'] == 'fresh' else 1


if __name__ == '__main__':
    sys.exit(main())
