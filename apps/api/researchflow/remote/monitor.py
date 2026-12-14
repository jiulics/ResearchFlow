"""Read-only Linux resource sampling. No persistent agent or remote files are needed."""

import json
import shlex

from fastapi import HTTPException

from ..workspace.links import now

SAMPLE = r"""
import csv, json, os, shutil, subprocess, time

def counters():
    with open('/proc/stat') as f:
        fields = list(map(int, f.readline().split()[1:9]))
    return sum(fields), sum(fields[3:5])

def gpus():
    fields = 'index,name,utilization.gpu,memory.used,memory.total'
    try:
        output = subprocess.check_output(['nvidia-smi', '--query-gpu='+fields,
            '--format=csv,noheader,nounits'], text=True, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return []
    cards = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) == 5:
            index, name, util, used, total = row
            cards.append({'index':index,'name':name,'util':int(util) if util.isdigit() else None,
                          'used':int(used) if used.isdigit() else None,
                          'total':int(total) if total.isdigit() else None})
    return cards

start, idle = counters()
time.sleep(0.25)
end, idle_end = counters()
cpu = round(100*(1-(idle_end-idle)/(end-start)),1) if end>start else None
with open('/proc/meminfo') as f:
    mem = {line.split(':')[0]: int(line.split()[1]) for line in f}
disk = shutil.disk_usage(os.path.expanduser('~'))
print(json.dumps({'cpu':cpu, 'memory':{'used':mem['MemTotal']-mem['MemAvailable'],
    'total':mem['MemTotal']},'disk':{'used':disk.used,'total':disk.total},'gpus':gpus()}))
"""


async def sample(connection) -> dict:
    result = await connection.run(shlex.join(["python3", "-c", SAMPLE]), timeout=10)
    if result.exit_status:
        raise HTTPException(502, "无法读取指标，请确认系统为 Linux 且安装了 Python 3")
    try:
        return {**json.loads(result.stdout), "sampled_at": now()}
    except (ValueError, TypeError) as exc:
        raise HTTPException(502, "服务器返回的指标格式无效") from exc
