"""Strict replay comparison and complete-only, no-replace publication."""
import json
import math
import os
from pathlib import Path
import tempfile


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError('duplicate JSON key')
    return obj


def finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('non-finite JSON value')
    return number


def decode(data, types=dict):
    obj = json.loads(data, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)
    if not isinstance(obj, types):
        raise ValueError('expected object')
    return obj


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(',', ':')) + '\n').encode()


def verify(data, expected):
    if encode(decode(data)) != encode(expected):
        raise ValueError('replay mismatch')


def publish(path, result):
    """Never replace a previous run. A failed hard link is a failed save."""
    path = Path(path)
    payload = encode(result)
    verify(payload, result)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, suffix='.partial')
    tmp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as temp:
            temp.write(payload)
            temp.flush()
            os.fsync(temp.fileno())
        verify(tmp.read_bytes(), result)
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    verify(path.read_bytes(), result)
