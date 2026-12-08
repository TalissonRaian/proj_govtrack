import type { Indicador } from './api'
import { brlTotal, num } from './format'

const vezes = (r: number | null | undefined) => (r ?? 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 })

/** Explicação do indicador exibido (por preço unitário dos itens ou, sem itens comparáveis, por valor total). */
export function explicarIndicador(ind: Indicador, tipo?: string | null): string {
  if (ind.base === 'itens') {
    const { comparados, n, acima, pior_razao } = ind.itens
    const base = `${num(comparados)} de ${num(n)} ${n === 1 ? 'item foi comparado' : 'itens foram comparados'} com o preço unitário de itens semelhantes em outras licitações.`
    if (ind.nivel === 'normal') return `${base} Nenhum ficou fora do padrão (o maior está ${vezes(pior_razao)} vezes a mediana).`
    return `${base} ${num(acima)} ${acima === 1 ? 'item está' : 'itens estão'} fora do padrão; o maior está ${vezes(pior_razao)} vezes a mediana.`
  }
  switch (ind.nivel) {
    case 'nao_informado':
      return 'O valor não foi informado (ou é zero) no PNCP, por isso não é comparado.'
    case 'sem_base':
      return ind.categoria === 'outros' || !ind.categoria
        ? 'Não há itens com preço unitário comparável e o objeto não se encaixa em nenhuma categoria.'
        : `Não há itens com preço unitário comparável, e há menos de 10 registros na categoria ${ind.categoria_nome}.`
    default: {
      const ehEmpenho = (tipo ?? '').toLowerCase().includes('empenho')
      const grupo = ind.comparado_com_tipo ? (ehEmpenho ? 'empenhos' : 'contratos') : 'contratos e empenhos'
      return `Comparação preliminar pelo valor total (sem itens comparáveis): ${vezes(ind.valor_total.razao_mediana)} vezes a mediana (${brlTotal(ind.mediana_grupo ?? 0)}) de ${num(ind.n_grupo ?? 0)} ${grupo} da categoria ${ind.categoria_nome}.`
    }
  }
}
