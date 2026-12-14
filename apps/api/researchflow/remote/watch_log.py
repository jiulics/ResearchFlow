"""Read one chosen file on the remote Linux host, keeping its directory and inode pinned."""

OPEN_FILE = r"""
import stat

def log_fd(path):
    # Resolve each component by descriptor. Never traverse links or open a pipe/device.
    parent = os.open('/', os.O_PATH | os.O_DIRECTORY)
    try:
        parts = path.split('/')[1:]
        for name in parts[:-1]:
            child = os.open(name, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        target = os.open(parts[-1], os.O_PATH | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        info = os.fstat(target)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
            raise PermissionError()
        return os.open('/proc/self/fd/' + str(target), os.O_RDONLY | os.O_NONBLOCK)
    finally:
        os.close(target)
"""

LOG_READER = (
    OPEN_FILE
    + r"""
import codecs
import hashlib

LIMIT = 16384

def checkpoint(fd, cursor):
    if not cursor:
        return ''
    width = min(cursor, 128)
    prefix = os.pread(fd, width, 0)
    boundary = os.pread(fd, width, cursor - width)
    if len(prefix) != width or len(boundary) != width:
        raise OSError()
    return hashlib.sha256(prefix + boundary).hexdigest()

def reset_reason(fd, info, file_id, old):
    if not old['file_id']:
        return 'initial'
    if file_id != old['file_id']:
        return 'rotated'
    if old['cursor'] > info.st_size:
        return 'truncated'
    if checkpoint(fd, old['cursor']) != old['stamp']:
        return 'rewritten'
    return None

def log_chunk(fd, old):
    info = os.fstat(fd)
    file_id = hashlib.sha256(('%d:%d' % (info.st_dev, info.st_ino)).encode()).hexdigest()
    reason = reset_reason(fd, info, file_id, old)
    start = max(0, info.st_size - LIMIT) if reason else old['cursor']
    count = min(LIMIT, info.st_size - start)
    block = os.pread(fd, count, start)
    if len(block) != count:
        raise OSError()
    skip = 0
    while reason and start and skip < min(3, count) and block[skip] & 0xc0 == 0x80:
        skip += 1
    decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
    text = decoder.decode(block[skip:])
    cursor = start + count - len(decoder.getstate()[0])
    stamp = checkpoint(fd, cursor)
    if os.pread(fd, count, start) != block:
        raise OSError()
    return {'log':text, 'cursor':cursor, 'file_id':file_id, 'stamp':stamp,
            'more':start + count < info.st_size, 'reset_reason':reason, 'status':'ok'}

def read_log(path, old):
    if not path:
        return {'status':'none'}
    try:
        fd = log_fd(path)
        try:
            return log_chunk(fd, old)
        finally:
            os.close(fd)
    except FileNotFoundError:
        return {'status':'missing'}
    except OSError:
        return {'status':'unreadable'}
"""
)
