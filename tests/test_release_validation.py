import hashlib
from costleak.enterprise.validation import verify_files, screen_rows


def test_snapshot_integrity(tmp_path):
    (tmp_path/'metadata.json').write_bytes(b'{}')
    (tmp_path/'data.parquet').write_bytes(b'example')
    key = hashlib.sha256(b'{}example').hexdigest()
    assert verify_files(tmp_path, key)
    (tmp_path/'data.parquet').write_bytes(b'changed')
    assert not verify_files(tmp_path, key)


def test_screen_currency_separation_and_limit():
    rows = [{'currency':'EUR','total_amount':i} for i in range(30)]
    rows += [{'currency':'EUR','total_amount':1000}, {'currency':'INR','total_amount':100000}]
    result = screen_rows(iter(rows), 32)
    assert result['sample_rows'] == 32
    assert result['groups'][0]['candidate_count'] == 1
    assert result['groups'][0]['examples'][0]['index'] == 30
    assert result['groups'][1]['status'] == 'insufficient sample'
    assert screen_rows(iter(rows), 30)['sample_rows'] == 30
