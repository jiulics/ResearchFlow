"""Read-only Linux resource sampling. No persistent agent or remote files are needed."""

import json
import shlex

from fastapi import HTTPException

from ..workspace.links import now

SAMPLE = r"""
import csv, json, math, os, shutil, subprocess, time

def counters():
    with open('/proc/stat') as f:
        fields = list(map(int, f.readline().split()[1:9]))
    return sum(fields), sum(fields[3:5])

def interfaces():
    try:
        with open('/proc/net/dev') as f:
            lines = f.readlines()[2:]
    except OSError:
        return {}
    result = {}
    for line in lines:
        name, _, row = line.partition(':')
        data = row.split()
        if name.strip() != 'lo' and len(data) >= 9 and data[0].isdigit() and data[8].isdigit():
            result[name.strip()] = (int(data[0]), int(data[8]))
    return result

def network(before, after, seconds):
    def per_second(old, new):
        return round((new-old)/seconds, 1) if seconds > 0 and new >= old else None
    return [{'name':name,
             'rx_bytes_per_second':per_second(before[name][0], after[name][0]),
             'tx_bytes_per_second':per_second(before[name][1], after[name][1])}
            for name in sorted(before.keys() & after.keys())]

def amount(text):
    text = text.strip()
    return int(text) if text.isdigit() else None

def reading(raw, minimum=0):
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) and value >= minimum else None

def query_cards(fields, timeout):
    args = ['nvidia-smi', '--query-gpu='+fields, '--format=csv,noheader,nounits']
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=timeout)

def gpu_rows():
    base = 'index,name,utilization.gpu,memory.used,memory.total,memory.free'
    try:
        return query_cards(base+',temperature.gpu,power.draw,power.limit', 5)
    except subprocess.SubprocessError as exc:
        # Older drivers may reject the additional columns. A timed out probe need not repeat.
        if getattr(exc, 'returncode', None) is None:
            raise
        return query_cards(base, 3)

def gpus():
    try:
        output = gpu_rows()
    except (OSError, subprocess.SubprocessError):
        return []
    cards = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) not in (6, 9):
            continue
        index, name, util, used, total, free = row[:6]
        temp, watts, limit = row[6:] or ('', '', '')
        cards.append({'index':index, 'name':name, 'util':amount(util), 'used':amount(used),
                      'total':amount(total), 'free':amount(free), 'temperature_c':reading(temp, -273.15),
                      'power_w':reading(watts), 'power_limit_w':reading(limit)})
    return cards

def home_disk():
    try:
        disk = shutil.disk_usage(os.path.expanduser('~'))
    except OSError:
        return {'used':None, 'total':None, 'free':None}
    # Unprivileged free space excludes reserved filesystem blocks.
    return {'used':disk.used, 'total':disk.total, 'free':disk.free}

start, idle = counters()
prior = interfaces()
begin = time.monotonic()
time.sleep(0.25)
current = interfaces()
seconds = time.monotonic()-begin
end, idle_end = counters()
cpu = round(100*(1-(idle_end-idle)/(end-start)),1) if end>start else None
with open('/proc/meminfo') as f:
    mem = {line.split(':')[0]: int(line.split()[1]) for line in f}
total, available = mem.get('MemTotal'), mem.get('MemAvailable')
used = total-available if total and available is not None else None
print(json.dumps({'cpu':cpu, 'network':network(prior, current, seconds),
    'network_seconds':seconds, 'memory':{'used':used, 'total':total},
    'disk':home_disk(),'gpus':gpus()}))
"""


COMMAND = shlex.join(["python3", "-I", "-B", "-S", "-c", SAMPLE])


async def sample(connection) -> dict:
    result = await connection.run(COMMAND, timeout=10)
    if result.exit_status:
        raise HTTPException(502, "无法读取指标，请确认系统为 Linux 且安装了 Python 3")
    try:
        return {**json.loads(result.stdout), "sampled_at": now()}
    except (ValueError, TypeError) as exc:
        raise HTTPException(502, "服务器返回的指标格式无效") from exc
