import { useQuery, keepPreviousData } from '@tanstack/react-query'

export type Esfera = 'F' | 'E' | 'M'

export interface Filtros {
  inicio?: string
  fim?: string
  municipio?: string
  orgao?: string
  esfera?: Esfera
}

export interface Resumo {
  contratos: { qtd: number; valor_global: number; fornecedores: number; orgaos: number }
  contratacoes: { qtd: number; valor_estimado: number }
  propostas_abertas: number
}

export interface MesSerie {
  mes: string
  contratos_qtd: number
  contratos_valor: number
  contratacoes_qtd: number
  contratacoes_valor: number
}

export interface ItemRanking {
  nome: string | null
  qtd: number
  valor: number
  cnpj?: string
  ibge?: string
  ni?: string
  esfera?: Esfera
  tipo_pessoa?: string
  id?: number
}

export interface Opcoes {
  municipios: { ibge: string; nome: string }[]
  orgaos: { cnpj: string; nome: string; esfera: Esfera }[]
  periodo: { inicio: string | null; fim: string | null }
}

export interface Saude {
  status: string
  ultima_carga: string | null
  detalhes_carga: Record<string, number> | null
}

export type Ordenacao = 'valor' | 'qtd'

async function get<T>(rota: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') qs.set(k, String(v))
  const resp = await fetch(`/api${rota}${qs.size ? `?${qs}` : ''}`)
  if (!resp.ok) throw new Error(`Erro ${resp.status} ao consultar ${rota}`)
  return resp.json() as Promise<T>
}

const opcoesComuns = { placeholderData: keepPreviousData }

export const useOpcoes = () => useQuery({ queryKey: ['opcoes'], queryFn: () => get<Opcoes>('/filtros/opcoes') })

export const useSaude = () => useQuery({ queryKey: ['saude'], queryFn: () => get<Saude>('/saude') })

export const useResumo = (f: Filtros) =>
  useQuery({ queryKey: ['resumo', f], queryFn: () => get<Resumo>('/resumo', { ...f }), ...opcoesComuns })

export const useSerieMensal = (f: Filtros) =>
  useQuery({ queryKey: ['serie', f], queryFn: () => get<MesSerie[]>('/serie-mensal', { ...f }), ...opcoesComuns })

export type TipoRanking = 'orgaos' | 'municipios' | 'fornecedores' | 'modalidades'

export const useRanking = (tipo: TipoRanking, f: Filtros, ordenar: Ordenacao, limite = 10) =>
  useQuery({
    queryKey: ['ranking', tipo, f, ordenar, limite],
    queryFn: () =>
      get<ItemRanking[]>(`/rankings/${tipo}`, {
        ...f,
        ordenar,
        ...(tipo === 'modalidades' ? {} : { limite }),
      }),
    ...opcoesComuns,
  })
