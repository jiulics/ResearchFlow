export const statusLabel = { unread: '未读', reading: '在读', read: '已读' }

export function displayDate(iso: string) {
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(iso))
}

export function bytes(size: number) {
  if (size < 1024) return size + ' B'
  if (size < 1048576) return (size / 1024).toFixed(1) + ' KB'
  if (size >= 1024 ** 3) return (size / 1024 ** 3).toFixed(2) + ' GiB'
  return (size / 1048576).toFixed(1) + ' MB'
}
