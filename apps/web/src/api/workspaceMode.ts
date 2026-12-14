// A tab keeps its own sample session. Never fall back to the main library on expiry.
const marker = 'researchflow.sample'
const browser = typeof window !== 'undefined'
export const isExample = browser && new URL(location.href).searchParams.get('example') === '1'
export const exampleId = isExample ? sessionStorage.getItem(marker) || 'expired' : ''
const prefix = isExample ? marker + '.' + exampleId + '.' : ''

function scoped(storage: () => Storage) {
  return {
    getItem: (key: string) => storage().getItem(prefix + key),
    setItem: (key: string, value: string) => storage().setItem(prefix + key, value),
    removeItem: (key: string) => storage().removeItem(prefix + key),
    clearPrefix: (group: string) => {
      const target = storage()
      for (const key of Object.keys(target)) {
        if (key.startsWith(prefix + group)) target.removeItem(key)
      }
    },
  }
}

export const viewStorage = scoped(() => (isExample ? sessionStorage : localStorage))
export const tabStorage = scoped(() => sessionStorage)

export function startExample(id: string) {
  sessionStorage.setItem(marker, id)
  sessionStorage.setItem(marker + '.return', location.hash || '#/overview')
  location.replace('/?example=1#/tour')
}

export function leaveExample() {
  const destination = sessionStorage.getItem(marker + '.return')
  for (const key of Object.keys(sessionStorage)) {
    if (prefix && key.startsWith(prefix)) sessionStorage.removeItem(key)
  }
  sessionStorage.removeItem(marker)
  sessionStorage.removeItem(marker + '.return')
  location.replace('/' + (destination?.startsWith('#/') ? destination : '#/overview'))
}
