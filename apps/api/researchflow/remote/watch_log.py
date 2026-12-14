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
VISIBLE = 65536
MAX_HISTORY = 3 * VISIBLE

def read_bytes(fd, start, count):
    parts = []
    while count:
        width = min(count, LIMIT)
        data = os.pread(fd, width, start)
        if len(data) != width:
            raise OSError()
        parts.append(data)
        count -= width
        start += width
    return b''.join(parts)

def visible(data):
    # The renderer retains 65536 UTF-16 units, dropping an initial split surrogate.
    if len(data) <= VISIBLE:
        return data
    if data.isascii():
        return data[-VISIBLE:]
    try:
        units = data.decode('utf-8').encode('utf-16-le')
    except UnicodeDecodeError:
        # Replacement glyphs cannot be mapped back to a unique number of raw bytes.
        return data[-MAX_HISTORY:]
    text = units[-2 * VISIBLE:].decode('utf-16-le', errors='ignore')
    return data[-len(text.encode('utf-8')):]

def checkpoint(data):
    if not data:
        return ''
    # Preserve the 64-hex wire shape. Legacy first/last stamps reset once.
    return '%06x' % len(data) + hashlib.sha256(data).hexdigest()[:58]

def previous(fd, info, file_id, old):
    cursor = old['cursor']
    if not old['file_id']:
        return 'initial', b''
    if file_id != old['file_id']:
        return 'rotated', b''
    if cursor > info.st_size:
        return 'truncated', b''
    if not cursor and not old['stamp']:
        return None, b''
    width = int(old['stamp'][:6] or '0', 16)
    if 0 < width <= min(cursor, MAX_HISTORY):
        history = read_bytes(fd, cursor - width, width)
        if checkpoint(history) == old['stamp']:
            return None, history
    return 'rewritten', b''

def log_chunk(fd, old):
    info = os.fstat(fd)
    file_id = hashlib.sha256(('%d:%d' % (info.st_dev, info.st_ino)).encode()).hexdigest()
    reason, history = previous(fd, info, file_id, old)
    start = max(0, info.st_size - LIMIT) if reason else old['cursor']
    count = min(LIMIT, info.st_size - start)
    block = read_bytes(fd, start, count)
    skip = 0
    while reason and start and skip < min(3, count) and block[skip] & 0xc0 == 0x80:
        skip += 1
    decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
    text = decoder.decode(block[skip:])
    consumed = count - len(decoder.getstate()[0])
    cursor = start + consumed
    # Bind the token to the returned bytes. Never sign bytes from a later reread.
    retained = visible(history + block[skip:consumed])
    if read_bytes(fd, start - len(history), len(history) + count) != history + block:
        raise OSError()
    return {'log':text, 'cursor':cursor, 'file_id':file_id, 'stamp':checkpoint(retained),
            'more':start + count < os.fstat(fd).st_size, 'reset_reason':reason, 'status':'ok'}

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
