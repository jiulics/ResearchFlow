export function isolated(values: (number | null)[]) {
  return values.flatMap((v, i) =>
    v != null && values[i - 1] == null && values[i + 1] == null
      ? [{ x: (i / Math.max(1, values.length - 1)) * 760, y: 100 - v }]
      : [],
  )
}
export function path(values: (number | null)[]) {
  return values
    .map((v, i) =>
      v === null
        ? ''
        : (values[i - 1] == null ? 'M' : 'L') +
          (i / Math.max(1, values.length - 1)) * 760 +
          ' ' +
          (100 - v),
    )
    .join(' ')
}
