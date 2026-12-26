"""POSIX example. Use an operator-owned directory outside the site, serve only current/."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile

from check_contracts import validate_generated
from sync_rules import BASE, SHA, get, locked, publication_state, validate_manifest


def publication(path):
    return validate_manifest(json.loads((path / 'manifest.json').read_bytes()))


def check_age(published, rollback=False):
    state = publication_state((datetime.now(timezone.utc) - published).total_seconds())
    if state == 'future' or (state == 'stale' and not rollback):
        raise ValueError(state)
    return state


def activate(root, sha, *, rollback=False, fetch=get):
    """Pin one trusted release SHA. A rollback reads only an existing local generation."""
    if not SHA.fullmatch(sha):
        raise ValueError('expected full lowercase SHA')
    root = Path(root)
    with locked(root):
        link = root / 'current'
        previous = os.readlink(link) if link.is_symlink() else None
        if ((link.exists() and previous is None)
                or (previous is not None and not SHA.fullmatch(previous))):
            raise ValueError('unexpected current path')
        dest = root / sha
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp) / 'snapshot'
            if not rollback and not os.path.lexists(dest):
                stage.mkdir()
                prefix = BASE + sha + '/'
                raw = fetch(prefix + 'manifest.json')
                manifest = json.loads(raw)
                check_age(validate_manifest(manifest))  # Check age and paths before downloading files.
                (stage / 'manifest.json').write_bytes(raw)
                for name in manifest['files']:
                    path = stage / name
                    path.parent.mkdir(exist_ok=True, parents=True)
                    with path.open('xb') as stream:
                        stream.write(fetch(prefix + name))
                candidate = stage
            else:
                candidate = dest

            validate_generated(candidate, require_variants=True)
            published = publication(candidate)
            state = check_age(published, rollback)
            if previous and previous != sha and not rollback:
                if published <= publication(root / previous):
                    raise ValueError('publication_not_newer')
            if candidate == stage:
                stage.rename(dest)
            pending = Path(tmp) / 'next'
            pending.symlink_to(sha, target_is_directory=True)
            os.replace(pending, link)
            return {'current': sha, 'previous': previous, 'freshness': state}
