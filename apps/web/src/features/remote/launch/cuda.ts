export type CudaDevices = number[] | null
export type CudaMode = 'inherit' | 'hidden' | 'ordered'
export type CudaPlan = { devices: CudaDevices; error: string }

export function planCuda(mode: CudaMode, order: string): CudaPlan {
  if (mode === 'inherit') return { devices: null, error: '' }
  if (mode === 'hidden') return { devices: [], error: '' }
  const fail = (error: string): CudaPlan => ({ devices: null, error })
  if (!order.trim()) return fail('请输入至少一个设备编号。')
  const tokens = order.split(/[,，]/).map((id) => id.trim())
  if (tokens.length > 128) return fail('最多指定 128 个设备。')
  const ids = new Set<number>()
  for (const id of tokens) {
    if (!/^[0-9]+$/.test(id) || Number(id) > 2147483647)
      return fail('请用逗号分隔 0 至 2147483647 的整数编号。')
    if (ids.has(Number(id))) return fail('设备编号 ' + Number(id) + ' 重复，请只填写一次。')
    ids.add(Number(id))
  }
  return { devices: [...ids], error: '' }
}

export function cudaSetting(devices: CudaDevices) {
  if (devices === null) return 'CUDA 可见设备沿用远端用户服务设置'
  if (!devices.length) return '隐藏全部 CUDA 设备（CUDA_VISIBLE_DEVICES 设为空）'
  return 'CUDA_VISIBLE_DEVICES=' + devices.join(',')
}

export function cudaMapping(devices: number[]) {
  return devices.map((id, index) => 'cuda:' + index + ' → 编号 ' + id)
}

export function deviceHint(args: string[]) {
  return args.some((arg) => /^(?:--?)?devices?(?:\s|=|$)/i.test(arg))
    ? '训练参数中包含 device。研流会原样传递，请核对训练程序如何处理设备编号。'
    : ''
}

export function confirmCuda(devices: CudaDevices, args: string[]) {
  const order = devices?.length ? '预期逻辑卡序 ' + cudaMapping(devices).join('，') : ''
  return [cudaSetting(devices), order, deviceHint(args)].filter(Boolean).join('\n')
}
