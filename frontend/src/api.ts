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

// ------------------------------------------------------------- contratos
export type NivelIndicador = 'normal' | 'acima' | 'muito_acima' | 'sem_base' | 'nao_informado'
export type SituacaoContrato = 'vigente' | 'vencendo' | 'encerrado' | 'sem_vigencia'

export interface Indicador {
  nivel: NivelIndicador
  categoria: string | null
  categoria_nome: string | null
  n_grupo: number | null
  mediana_grupo: number | null
  razao_mediana: number | null
  comparado_com_tipo: boolean
  /** base do indicador exibido: preço unitário dos itens ou valor total (preliminar) */
  base: 'itens' | 'valor'
  razao: number | null
  valor_total: { nivel: NivelIndicador; razao_mediana: number | null }
  itens: { n: number; comparados: number; acima: number; nivel: NivelIndicador | null; pior_razao: number | null }
}

export interface ItemContrato {
  numero: number
  descricao: string | null
  unidade: string | null
  material_servico: 'M' | 'S' | null
  quantidade: number | null
  valor_unitario: number | null
  valor_total: number | null
  valor_unitario_estimado: number | null
  comparacao: {
    nivel: NivelIndicador
    metodo: 'catalogo' | 'descricao' | '-' | null
    n_licitacoes: number | null
    mediana_unitaria: number | null
    razao_mediana: number | null
  }
}

export interface ContratoResumo {
  id: string
  numero_contrato: string | null
  tipo: string | null
  objeto: string | null
  valor_global: number | null
  data_publicacao: string | null
  data_assinatura: string | null
  vigencia_inicio: string | null
  vigencia_fim: string | null
  situacao: SituacaoContrato
  orgao: { cnpj: string; nome: string; esfera: Esfera | null }
  municipio: string | null
  fornecedor: { ni: string | null; nome: string | null; tipo_pessoa: string | null }
  indicador: Indicador
  link_pncp: string | null
}

export interface ContratoDetalhe extends ContratoResumo {
  itens: ItemContrato[]
  processo: string | null
  categoria_processo: string | null
  valor_inicial: number | null
  valor_acumulado: number | null
  valor_parcela: number | null
  numero_parcelas: number | null
  atualizado_pncp: string | null
  unidade: { codigo: string; nome: string | null; municipio: string | null; uf: string | null }
  licitacao: {
    id: string
    link_pncp: string | null
    carregada: boolean
    modalidade: string | null
    objeto: string | null
    valor_estimado: number | null
    valor_homologado: number | null
    data_publicacao: string | null
    situacao: string | null
  } | null
}

export interface FiltrosContratos {
  q?: string
  fornecedor?: string
  tipo?: 'contrato' | 'empenho'
  situacao?: SituacaoContrato
  nivel?: NivelIndicador | 'sinalizados'
  categoria?: string
  ordenar?: 'data_desc' | 'valor_desc' | 'valor_asc' | 'razao_desc'
  pagina?: number
}

export interface ListaContratos {
  total: number
  pagina: number
  por_pagina: number
  itens: ContratoResumo[]
}

export interface AtipicosResumo {
  contagem: Record<NivelIndicador, number>
  por_base: { itens: number; valor: number }
  maiores: ContratoResumo[]
}

export interface CategoriaContrato {
  codigo: string
  nome: string
  qtd: number
}

export const POR_PAGINA = 25

export const useContratos = (f: Filtros, fc: FiltrosContratos) =>
  useQuery({
    queryKey: ['contratos', f, fc],
    queryFn: () => get<ListaContratos>('/contratos', { ...f, ...fc, por_pagina: POR_PAGINA }),
    ...opcoesComuns,
  })

export const useContrato = (id: string | null) =>
  useQuery({
    queryKey: ['contrato', id],
    queryFn: () => get<ContratoDetalhe>('/contratos/detalhe', { id: id ?? '' }),
    enabled: !!id,
  })

export const useAtipicosResumo = (f: Filtros) =>
  useQuery({ queryKey: ['atipicos', f], queryFn: () => get<AtipicosResumo>('/atipicos/resumo', { ...f }), ...opcoesComuns })

export const useCategorias = () =>
  useQuery({ queryKey: ['categorias'], queryFn: () => get<CategoriaContrato[]>('/contratos/categorias') })

// ----------------------------------------------------------- fornecedores
export interface FornecedorSugestao {
  ni: string | null
  nome: string | null
  tipo_pessoa: string | null
  filtravel: boolean
  qtd: number
  valor: number | null
}

export interface ResumoFornecedor {
  ni: string
  nome: string | null
  tipo_pessoa: string | null
  qtd: number
  valor: number | null
  orgaos: number
  municipios: number
  inicio: string | null
  fim: string | null
  fora_padrao: number
  principais_orgaos: { cnpj: string; nome: string; qtd: number; valor: number | null }[]
}

export const useBuscaFornecedores = (q: string) =>
  useQuery({
    queryKey: ['busca-fornecedores', q],
    queryFn: () => get<FornecedorSugestao[]>('/fornecedores/busca', { q }),
    enabled: q.trim().length >= 3,
    staleTime: 60_000,
  })

export const useResumoFornecedor = (ni: string | undefined, f: Filtros) =>
  useQuery({
    queryKey: ['resumo-fornecedor', ni, f],
    queryFn: () => get<ResumoFornecedor>('/fornecedores/resumo', { ...f, ni }),
    enabled: !!ni,
    ...opcoesComuns,
  })
