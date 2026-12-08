import { useState } from 'react'
import { useRanking, type Filtros, type ItemRanking, type Ordenacao, type TipoRanking } from '../api'
import { brl, brlTotal, cnpj, ESFERAS, nomeLegivel, num } from '../format'
import { BarList } from './BarList'
import { Card, Segmentado } from './Card'

interface Config {
  titulo: string
  subtitulo: string
  colunaNome: string
  chave: (i: ItemRanking) => string
  detalhe?: (i: ItemRanking) => string
  unidade: string
  padrao: Ordenacao
}

const CONFIG: Record<TipoRanking, Config> = {
  orgaos: {
    titulo: 'Órgãos que mais contrataram',
    subtitulo: 'Contratos publicados no período',
    colunaNome: 'Órgão',
    chave: (i) => i.cnpj ?? '',
    detalhe: (i) => `${cnpj(i.cnpj)} · ${ESFERAS[i.esfera ?? ''] ?? ''}`,
    unidade: 'contratos',
    padrao: 'valor',
  },
  municipios: {
    titulo: 'Municípios',
    subtitulo: 'Pela localização da unidade que contratou',
    colunaNome: 'Município',
    chave: (i) => i.ibge ?? i.nome ?? '',
    unidade: 'contratos',
    padrao: 'valor',
  },
  fornecedores: {
    titulo: 'Fornecedores que mais receberam',
    subtitulo: 'Valor global dos contratos firmados no período',
    colunaNome: 'Fornecedor',
    chave: (i) => i.ni ?? i.nome ?? '',
    detalhe: (i) => (i.tipo_pessoa === 'PF' ? `Pessoa física · ${i.ni}` : `CNPJ ${cnpj(i.ni)}`),
    unidade: 'contratos',
    padrao: 'valor',
  },
  modalidades: {
    titulo: 'Licitações por modalidade',
    subtitulo: 'Contratações publicadas no período (valor estimado)',
    colunaNome: 'Modalidade',
    chave: (i) => String(i.id ?? i.nome),
    unidade: 'licitações',
    padrao: 'qtd',
  },
}

export function Ranking({ tipo, filtros }: { tipo: TipoRanking; filtros: Filtros }) {
  const cfg = CONFIG[tipo]
  const [ordenar, setOrdenar] = useState<Ordenacao>(cfg.padrao)
  const { data, isLoading, error } = useRanking(tipo, filtros, ordenar)
  const itens = data ?? []
  const porValor = ordenar === 'valor'

  return (
    <Card
      titulo={cfg.titulo}
      subtitulo={cfg.subtitulo}
      carregando={isLoading}
      erro={error}
      vazio={itens.length === 0}
      acoes={
        <Segmentado
          rotulo="Ordenar por"
          valor={ordenar}
          onChange={setOrdenar}
          opcoes={[
            { valor: 'valor', texto: 'Valor' },
            { valor: 'qtd', texto: 'Quantidade' },
          ]}
        />
      }
      grafico={
        <BarList
          descricao={`${cfg.titulo}, ordenado por ${porValor ? 'valor' : 'quantidade'}`}
          itens={itens.map((i) => ({
            chave: cfg.chave(i),
            href:
              tipo === 'fornecedores' && i.tipo_pessoa !== 'PF' && /^\d{14}$/.test(i.ni ?? '')
                ? `?${new URLSearchParams([
                    ...(Object.entries(filtros).filter(([, v]) => v) as [string, string][]),
                    ['fornecedor', i.ni as string],
                  ])}#contratos`
                : undefined,
            nome: nomeLegivel(i.nome),
            medida: porValor ? i.valor : i.qtd,
            rotuloValor: porValor ? brl(i.valor) : num(i.qtd),
            dica: (
              <>
                {cfg.detalhe && <div>{cfg.detalhe(i)}</div>}
                <div>
                  {brlTotal(i.valor)} · {num(i.qtd)} {cfg.unidade}
                </div>
              </>
            ),
          }))}
        />
      }
      tabela={
        <table>
          <caption className="sr-only">{cfg.titulo}</caption>
          <thead>
            <tr>
              <th className="n">#</th>
              <th>{cfg.colunaNome}</th>
              <th className="n">Qtd.</th>
              <th className="n">Valor</th>
            </tr>
          </thead>
          <tbody>
            {itens.map((i, idx) => (
              <tr key={cfg.chave(i)}>
                <td className="n">{idx + 1}</td>
                <td>
                  {nomeLegivel(i.nome)}
                  {cfg.detalhe && <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>{cfg.detalhe(i)}</div>}
                </td>
                <td className="n">{num(i.qtd)}</td>
                <td className="n">{brlTotal(i.valor)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    />
  )
}
