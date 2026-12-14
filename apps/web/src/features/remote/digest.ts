export async function digest(data: Blob) {
  const sum = await crypto.subtle.digest('SHA-256', await data.arrayBuffer())
  return Array.from(new Uint8Array(sum), (v) => v.toString(16).padStart(2, '0')).join('')
}
