"""Single read-only sample. Remote inputs arrive on stdin, never as shell fragments."""

from .watch_log import LOG_READER

PROBE = (
    r"""
import csv, json, os, subprocess, sys, time
"""
    + LOG_READER
    + r"""
def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read().strip()

def process(pid):
    folder = '/proc/%d/' % pid
    # comm may include spaces or parenthesized text.
    fields = read(folder + 'stat').rsplit(')', 1)[1].split()
    status = dict(row.split(':', 1) for row in read(folder + 'status').splitlines() if ':' in row)
    uids = [int(v) for v in status['Uid'].split()]
    if any(uid != os.geteuid() for uid in uids):
        raise PermissionError()
    binding = {'uid':uids[0], 'start':fields[19], 'boot':read('/proc/sys/kernel/random/boot_id')}
    return {'binding':binding, 'state':fields[0], 'ticks':int(fields[11]) + int(fields[12]),
            'threads':int(fields[17]), 'rss':int(fields[21]) * os.sysconf('SC_PAGE_SIZE'),
            'at':time.monotonic()}

def gpu_usage(pid):
    try:
        # NVIDIA reports host PIDs. Only attach a match in Linux's initial PID namespace.
        if os.readlink('/proc/%d/ns/pid' % pid) != 'pid:[4026531836]':
            return None
        data = subprocess.check_output(['nvidia-smi',
            '--query-compute-apps=pid,gpu_uuid,used_gpu_memory',
            '--format=csv,noheader,nounits'], universal_newlines=True,
            stderr=subprocess.DEVNULL, timeout=4)
    except (OSError, subprocess.SubprocessError):
        return None
    matches = []
    for row in csv.reader(data.splitlines(), skipinitialspace=True):
        if len(row) == 3 and row[0] == str(pid) and row[1].startswith(('GPU-', 'MIG-')):
            matches.append({'uuid':row[1], 'used_mib':int(row[2]) if row[2].isdigit() else None})
    return matches

def verified(pid, binding):
    current = process(pid)
    if current['binding'] != binding:
        return {'state':'changed'}
    if current['state'] in ('X', 'x', 'Z'):
        return {'state':'ended'}
    return current

def observe(request):
    pid = request['pid']
    before = process(pid)
    binding = before['binding']
    if request['expected'] and request['expected'] != binding:
        return {'state':'changed'}
    if before['state'] in ('X', 'x', 'Z'):
        return {'state':'ended'}
    devices = gpu_usage(pid)
    time.sleep(0.25)
    after = verified(pid, binding)
    if 'binding' not in after:
        return after
    chunk = read_log(request['path'], request['position'])
    if request['path']:
        after = verified(pid, binding)
        if 'binding' not in after:
            return after
    delta = after['ticks'] - before['ticks']
    elapsed = (after['at'] - before['at']) * os.sysconf('SC_CLK_TCK')
    cpu = round(100 * delta / elapsed, 1) if elapsed > 0 and delta >= 0 else None
    return {'state':'observed', 'process_state':after['state'], 'binding':binding,
            'cpu':cpu, 'rss':after['rss'], 'threads':after['threads'],
            'gpus':devices, 'chunk':chunk}

try:
    result = observe(json.load(sys.stdin))
except (FileNotFoundError, ProcessLookupError):
    result = {'state':'absent'}
except PermissionError:
    result = {'state':'denied'}
print(json.dumps(result))
"""
)
