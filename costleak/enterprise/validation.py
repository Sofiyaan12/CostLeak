"""Streaming snapshot integrity and bounded exploratory screening."""
import hashlib
from collections import defaultdict
from pathlib import Path
from costleak.enterprise.statistics import robust_scores


def verify_files(folder: Path, key: str):
    digest = hashlib.sha256((folder / 'metadata.json').read_bytes())
    with (folder / 'data.parquet').open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest() == key


def screen_rows(rows, limit=10000):
    """First eligible rows, not a representative sample; currency-separated."""
    if not 1 <= limit <= 10000:
        raise ValueError('Invalid sample limit')
    groups = defaultdict(list)
    count = 0
    for index, row in enumerate(rows):
        currency, amount = row['currency'], row['total_amount']
        if currency is None or amount is None:
            continue
        groups[currency].append((index, amount))
        count += 1
        if count == limit:
            break
    results = []
    for currency, group in sorted(groups.items()):
        result = robust_scores([amount for _, amount in group])
        candidates = result['candidates']
        results.append({'currency': currency, 'sample_rows': len(group), 'status': result['status'],
                        'candidate_count': len(candidates), 'examples': [dict(c, index=group[c['index']][0]) for c in candidates[:20]]})
    return {'sample_rows': count, 'limit': limit, 'method': 'First eligible rows; modified Z-score > 3.5 in absolute value; not confirmed loss', 'groups': results}
