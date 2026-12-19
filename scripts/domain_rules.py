"""Exact/suffix operations for positive-only routing datasets."""
import re

from psl_snapshot import detail_boundaries
from public_formats import WEBRTC_KEYWORDS


def parents(domain):
    parts = domain.split('.')
    return ['.'.join(parts[index:]) for index in range(len(parts))]


def matches(domain, exact, suffix):
    return domain in exact or any(parent in suffix for parent in parents(domain))


def exclude_foreign(exact, suffix, foreign_exact, foreign_suffix):
    # A positive suffix cannot express an exception below it. A full name can.
    foreign_parents = {parent for domain in foreign_exact | foreign_suffix for parent in parents(domain)}
    exact = {domain for domain in exact if not matches(domain, foreign_exact, foreign_suffix)}
    suffix = {domain for domain in suffix if domain not in foreign_parents
              and foreign_suffix.isdisjoint(parents(domain))}
    return exact, suffix


LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
TAGS = re.compile(r'@!?[a-zA-Z0-9_-]+(?:,@!?[a-zA-Z0-9_-]+)*')


def parse_details(text):
    """Parse the tagged geolocation-cn format without changing the primary list grammar."""
    exact, suffix, flagged = set(), set(), set()
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith(('#', '//', 'regexp:', 'keyword:')):
            continue
        kind, _, value = line.partition(':')
        name, separator, tags = value.partition(':')
        labels = name.lower().split('.')
        if (kind not in ('domain', 'full') or not name.isascii() or len(name) > 253 or labels[-1].isdigit()
                or not all(LABEL.fullmatch(label) for label in labels)
                or (separator and not TAGS.fullmatch(tags))):
            raise ValueError(f'invalid_china_detail_line:{number}')
        name = name.lower()
        if tags and tags != '@cn':
            # An ignored tag on a child must also veto a proposed parent suffix.
            flagged.add(name)
        elif '.' in name:
            (exact if kind == 'full' else suffix).add(name)
    return exact, suffix, flagged


def domestic_details(text, removed, *, direct, proxy, private, reject):
    """Only repair holes caused by a more specific proxy exception."""
    exact, suffix, flagged = parse_details(text)
    if not 1000 <= len(exact) + len(suffix) <= 500000:
        raise ValueError('china_details_empty_truncated_or_oversized')
    roots = {name for name in removed if not matches(name, *proxy)}
    boundaries, wildcards = detail_boundaries()

    def eligible(name):
        return (not roots.isdisjoint(parents(name)[1:])
                and not matches(name, *direct)
                and not any(word in name for word in WEBRTC_KEYWORDS)
                and name not in boundaries and name.partition('.')[2] not in wildcards)

    # Test both directions. A narrow existing exception must survive even in
    # consumers that only load direct, including legacy DNS policies.
    candidates, subtrees = exclude_foreign(
        {name for name in exact if eligible(name)}, {name for name in suffix if eligible(name)},
        proxy[0] | private[0], proxy[1] | private[1])
    # A domain entry explicitly covers its own name. If only a descendant
    # conflicts with a reject or tag, retain that name as an exact match.
    # A tag/reject on the name or an enclosing suffix vetoes both forms.
    new_exact, new_suffix = exclude_foreign(
        candidates | subtrees, subtrees, set(reject[0]), set(reject[1]) | flagged)
    new_exact -= new_suffix
    report = {
        'usable_entries': len(exact) + len(suffix), 'flagged_names': len(flagged),
        'pruned_parents': len(roots), 'added_exact': len(new_exact), 'added_suffix': len(new_suffix),
        'narrowed_to_exact': len(new_exact - candidates),
    }
    return new_exact, new_suffix, report
