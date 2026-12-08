/** Leitura e escrita de parâmetros na URL (?chave=valor), preservando os demais e o #hash. */
export function lerParams<K extends string>(chaves: readonly K[]): Partial<Record<K, string>> {
  const qs = new URLSearchParams(window.location.search)
  const r: Partial<Record<K, string>> = {}
  for (const c of chaves) {
    const v = qs.get(c)
    if (v) r[c] = v
  }
  return r
}

export function gravarParams(valores: Record<string, string | number | undefined | null>) {
  const qs = new URLSearchParams(window.location.search)
  for (const [c, v] of Object.entries(valores)) {
    if (v === undefined || v === null || v === '') qs.delete(c)
    else qs.set(c, String(v))
  }
  const url = `${window.location.pathname}${qs.size ? `?${qs}` : ''}${window.location.hash}`
  window.history.replaceState(null, '', url)
}
