"""Ship a constant read-only CSV probe. Only the requested delta crosses the SSH channel."""

import shlex

from .watch_log import OPEN_FILE

CHUNK = 512 * 1024
PROBE = (
    OPEN_FILE
    + r"""
import base64, hashlib, json, os, sys

def digest(data):
    return hashlib.sha256(data).hexdigest()

def completed(data, success):
    # Keep the last unfinished record, including quoted newlines, out of the snapshot.
    if success and data.count(b'"') % 2 == 0:
        return len(data)
    end = data.rfind(b'\n') + 1
    if data.count(b'"', 0, end) % 2 == 0:
        return end
    while end:
        before = data.rfind(b'\n', 0, end - 1) + 1
        if data.count(b'"', before, end) % 2:
            return before
        end = before
    return 0

def reset(old, file_id, size, data):
    if not old['file_id']:
        return 'initial'
    if file_id != old['file_id']:
        return 'rotated'
    if old['cursor'] > size:
        return 'truncated'
    if digest(data[:old['cursor']]) != old['stamp']:
        return 'rewritten'
    return None

def version(info):
    return (info.st_dev, info.st_ino, info.st_size,
            getattr(info, 'st_mtime_ns', None), getattr(info, 'st_ctime_ns', None))

def unchanged(path, fd, original):
    # A pinned descriptor alone cannot see a replacement at the requested path.
    try:
        expected = version(original)
        if version(os.fstat(fd)) != expected:
            return False
        current = log_fd(path)
        try:
            return version(os.fstat(current)) == expected
        finally:
            os.close(current)
    except OSError:
        return False

def inspect(fd, old):
    info = os.fstat(fd)
    size = info.st_size
    if size > old['limit']:
        return {'status':'oversize'}
    with open('/proc/sys/kernel/random/boot_id', encoding='ascii') as f:
        identity = (f.read().strip(), info.st_dev, info.st_ino)
    file_id = digest(json.dumps(identity).encode())
    count = min(size, old['cursor'] + old['chunk'])
    raw = os.pread(fd, count, 0)
    if len(raw) != count or os.pread(fd, count, 0) != raw:
        return {'status':'changing'}
    reason = reset(old, file_id, size, raw)
    start = 0 if reason else old['cursor']
    data = raw[:start + old['chunk']]
    end = len(data)
    length = completed(data, old['success'] and end == size)
    frame = {'status':'ok', 'file_id':file_id, 'reset_reason':reason, 'size':size,
             'cursor':end, 'stamp':digest(data), 'length':length,
             'sha256':digest(data[:length]), 'block':base64.b64encode(data[start:]).decode()}
    # Do this last: even two identical preads can miss an appended final epoch.
    if (old['success'] or end == size) and not unchanged(old['path'], fd, info):
        return {'status':'changing'}
    return frame

def sample(old):
    try:
        fd = log_fd(old['path'])
    except FileNotFoundError:
        return {'status':'missing'}
    try:
        return inspect(fd, old)
    finally:
        os.close(fd)

try:
    result = sample(json.load(sys.stdin))
except OSError:
    result = {'status':'unreadable'}
print(json.dumps(result))
"""
)
COMMAND = shlex.join(["python3", "-I", "-S", "-B", "-c", PROBE])
