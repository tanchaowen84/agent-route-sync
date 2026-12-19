"""Pinned, local-only PSL input shared by the stdlib builder and the CI audit."""
from functools import lru_cache
import hashlib
from pathlib import Path


SNAPSHOT = Path(__file__).resolve().parents[1] / 'validation/psl/public_suffix_list.dat'
SNAPSHOT_SHA256 = '017501d3fa7911c60ac7e0f68df4122b07216c585c15dc30e0f0c74b8d13a2b9'


def verified_snapshot(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SNAPSHOT_SHA256:
        raise ValueError('PSL snapshot SHA-256 mismatch')
    return data.decode('utf-8')


@lru_cache(maxsize=1)
def detail_boundaries():
    """Deny every ICANN/PRIVATE boundary and ancestor, including wildcard parents.

    This deliberately over-excludes wildcard exceptions. No registrable-domain
    inference or network fetch is needed to select a safe subset.
    """
    names, wildcards = set(), set()
    for line in verified_snapshot(SNAPSHOT).splitlines():
        if not line or line.startswith(('//', '!')):
            continue
        # The pinned list contains normalized Unicode labels. Use their literal
        # A-labels rather than applying IDNA 2003 mappings (e.g. ß -> ss).
        labels = [part if part.isascii() else 'xn--' + part.encode('punycode').decode('ascii')
                  for part in line.split('.')]
        if labels[0] == '*':
            labels.pop(0)
            wildcards.add('.'.join(labels))
        for i in range(len(labels)):
            names.add('.'.join(labels[i:]))
    return frozenset(names), frozenset(wildcards)
