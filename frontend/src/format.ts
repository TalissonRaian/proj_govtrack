const brlCompacto = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  notation: 'compact',
  maximumFractionDigits: 1,
})
const brlCompleto = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
const inteiro = new Intl.NumberFormat('pt-BR')
const compacto = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 })

/** R$ 218,9 mi (abaixo de R$ 10 mil mostra o valor completo) */
export const brl = (v: number) => (Math.abs(v) < 10_000 ? brlCompleto.format(v) : brlCompacto.format(v))
export const brlTotal = (v: number) => brlCompleto.format(v)
export const num = (v: number) => inteiro.format(v)
export const numCompacto = (v: number) => (Math.abs(v) < 10_000 ? inteiro.format(v) : compacto.format(v))

export const cnpj = (v?: string | null) =>
  v && v.length === 14 ? v.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : (v ?? '')

const meses = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
/** "2026-11" -> "nov/26" */
export const mesCurto = (aaaamm: string) => {
  const [a, m] = aaaamm.split('-')
  return `${meses[Number(m) - 1]}/${a.slice(2)}`
}

/** "2026-11-30" -> "30/11/2026" */
export const dataBR = (iso?: string | null) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '')

export const ESFERAS: Record<string, string> = { F: 'Federal', E: 'Estadual', M: 'Municipal' }

/** Nomes do PNCP vêm em MAIÚSCULAS; deixa mais legível sem mudar siglas curtas. */
export const nomeLegivel = (s: string | null | undefined) => {
  if (!s) return '(sem nome)'
  if (s !== s.toUpperCase()) return s
  return s
    .toLowerCase()
    .split(/\s+/)
    .map((p, i) => {
      if (i > 0 && MINUSCULAS.has(p)) return p
      const nucleo = p.replace(/[.,;:()]+/g, '')
      if (SIGLAS.has(nucleo) || /[/\d]/.test(nucleo)) return p.toUpperCase() // siglas e tokens como S/A
      return p.charAt(0).toUpperCase() + p.slice(1)
    })
    .join(' ')
}

const MINUSCULAS = new Set(['de', 'da', 'do', 'das', 'dos', 'e', 'em', 'a', 'o', 'para'])
const SIGLAS = new Set(['ltda', 'me', 'epp', 'eireli', 'sa', 'der', 'ro', 'sus', 'tce', 'tj', 'mp', 'ifro', 'unir', 'caerd', 'detran', 'sesau', 'seduc'])
