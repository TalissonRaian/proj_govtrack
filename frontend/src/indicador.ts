import type { Indicador } from './api'
import { brlTotal, num } from './format'

/**
 * Frase que explica o indicador, ex.:
 * "12,4 vezes a mediana (R$ 3.666,67) de 40 contratos da categoria Gêneros alimentícios."
 */
export function explicarIndicador(ind: Indicador, tipo?: string | null): string {
  switch (ind.nivel) {
    case 'nao_informado':
      return 'O valor não foi informado (ou é zero) no PNCP, por isso não é comparado.'
    case 'sem_base':
      return ind.categoria === 'outros' || !ind.categoria
        ? 'O objeto não se encaixa em nenhuma categoria; não há contratos semelhantes para comparar.'
        : `Há menos de 10 registros na categoria ${ind.categoria_nome}; a comparação não seria confiável.`
    default: {
      const ehEmpenho = (tipo ?? '').toLowerCase().includes('empenho')
      const grupo = ind.comparado_com_tipo ? (ehEmpenho ? 'empenhos' : 'contratos') : 'contratos e empenhos'
      const vezes = (ind.razao_mediana ?? 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 })
      return `${vezes} vezes a mediana (${brlTotal(ind.mediana_grupo ?? 0)}) de ${num(ind.n_grupo ?? 0)} ${grupo} da categoria ${ind.categoria_nome}.`
    }
  }
}
