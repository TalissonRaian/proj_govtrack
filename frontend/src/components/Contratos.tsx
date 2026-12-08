import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, ExternalLink, Search } from 'lucide-react'
import {
  POR_PAGINA,
  useCategorias,
  useContratos,
  type ContratoResumo,
  type Filtros,
  type FiltrosContratos,
  type Opcoes,
} from '../api'
import { brl, brlTotal, dataBR, nomeLegivel, num } from '../format'
import { gravarParams, lerParams } from '../url'
import { DetalheContrato } from './DetalheContrato'
import { FiltrosBarra } from './FiltrosBarra'
import { BuscaFornecedor, CardFornecedor } from './Fornecedor'
import { SeloIndicador, SeloSituacao } from './Indicador'

const CHAVES = ['q', 'fornecedor', 'tipo', 'situacao', 'nivel', 'categoria', 'ordenar', 'pagina'] as const

function lerFiltrosContratos(): FiltrosContratos {
  const p = lerParams(CHAVES)
  return { ...p, pagina: p.pagina ? Math.max(1, Number(p.pagina) || 1) : undefined } as FiltrosContratos
}

interface Props {
  filtros: Filtros
  padrao: Filtros
  opcoes?: Opcoes
  onFiltros: (f: Filtros) => void
}

export function Contratos({ filtros, padrao, opcoes, onFiltros }: Props) {
  const [fc, setFc] = useState<FiltrosContratos>(lerFiltrosContratos)
  const [busca, setBusca] = useState(fc.q ?? '')
  const [aberto, setAberto] = useState<string | null>(() => lerParams(['contrato'] as const).contrato ?? null)
  const { data, isLoading, isFetching, error } = useContratos(filtros, fc)
  const { data: categorias } = useCategorias()

  useEffect(() => {
    gravarParams({ ...Object.fromEntries(CHAVES.map((c) => [c, undefined])), ...fc, pagina: fc.pagina && fc.pagina > 1 ? fc.pagina : undefined })
  }, [fc])
  useEffect(() => gravarParams({ contrato: aberto }), [aberto])

  // busca com atraso, para não consultar a cada tecla
  useEffect(() => {
    const t = setTimeout(() => {
      const q = busca.trim() || undefined
      setFc((f) => (f.q === q ? f : { ...f, q, pagina: 1 }))
    }, 400)
    return () => clearTimeout(t)
  }, [busca])

  const muda = <K extends keyof FiltrosContratos>(k: K, v: FiltrosContratos[K] | '') =>
    setFc((f) => ({ ...f, [k]: v === '' ? undefined : v, pagina: 1 }))

  const ordem = fc.ordenar ?? 'data_desc'
  const alternarValor = () => muda('ordenar', ordem === 'valor_desc' ? 'valor_asc' : 'valor_desc')
  const pagina = fc.pagina ?? 1
  const total = data?.total ?? 0
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA))
  const de = total ? (pagina - 1) * POR_PAGINA + 1 : 0
  const ate = Math.min(pagina * POR_PAGINA, total)
  const itens = data?.itens ?? []
  const algumFiltro = CHAVES.some((c) => c !== 'ordenar' && c !== 'pagina' && fc[c])

  const IconeOrdem = ({ ativo, desc }: { ativo: boolean; desc: boolean }) =>
    ativo ? desc ? <ArrowDown size={13} aria-hidden /> : <ArrowUp size={13} aria-hidden /> : null

  return (
    <>
      <div className="titulo-pagina">
        <h1>Contratos</h1>
        <p>Consulte cada contrato e empenho publicado no PNCP por órgãos em Rondônia, com os dados cadastrais e o link para o registro oficial.</p>
      </div>

      <FiltrosBarra filtros={filtros} opcoes={opcoes} onChange={onFiltros} padrao={padrao} />

      <form className="filtros filtros-contratos" role="search" aria-label="Filtros de contratos" onSubmit={(e) => e.preventDefault()}>
        <div className="campo campo-busca">
          <label htmlFor="c-busca">Buscar</label>
          <div className="input-icone">
            <Search size={16} aria-hidden />
            <input id="c-busca" type="search" placeholder="Objeto, fornecedor ou órgão" value={busca} onChange={(e) => setBusca(e.target.value)} />
          </div>
        </div>
        <BuscaFornecedor
          onCnpj={(cnpj) => muda('fornecedor', cnpj)}
          onNome={(nome) => {
            setBusca(nome)
            setFc((f) => ({ ...f, q: nome, pagina: 1 }))
          }}
        />
        <div className="campo">
          <label htmlFor="c-nivel">Indicador de valor</label>
          <select id="c-nivel" value={fc.nivel ?? ''} onChange={(e) => muda('nivel', e.target.value as FiltrosContratos['nivel'])}>
            <option value="">Todos</option>
            <option value="sinalizados">Fora do padrão (acima e muito acima)</option>
            <option value="muito_acima">Muito acima do padrão</option>
            <option value="acima">Acima do padrão</option>
            <option value="normal">Dentro do padrão</option>
            <option value="sem_base">Sem base de comparação</option>
            <option value="nao_informado">Valor não informado</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor="c-situacao">Situação</label>
          <select id="c-situacao" value={fc.situacao ?? ''} onChange={(e) => muda('situacao', e.target.value as FiltrosContratos['situacao'])}>
            <option value="">Todas</option>
            <option value="vigente">Vigente</option>
            <option value="vencendo">Vence em até 30 dias</option>
            <option value="encerrado">Encerrado</option>
            <option value="sem_vigencia">Sem vigência informada</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor="c-tipo">Tipo</label>
          <select id="c-tipo" value={fc.tipo ?? ''} onChange={(e) => muda('tipo', e.target.value as FiltrosContratos['tipo'])}>
            <option value="">Todos</option>
            <option value="contrato">Contratos</option>
            <option value="empenho">Empenhos</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor="c-categoria">Categoria do objeto</label>
          <select id="c-categoria" value={fc.categoria ?? ''} onChange={(e) => muda('categoria', e.target.value)}>
            <option value="">Todas</option>
            {categorias?.map((c) => (
              <option key={c.codigo} value={c.codigo}>
                {c.nome}
              </option>
            ))}
          </select>
        </div>
        <div className="campo">
          <label htmlFor="c-ordem">Ordenar por</label>
          <select id="c-ordem" value={ordem} onChange={(e) => muda('ordenar', e.target.value as FiltrosContratos['ordenar'])}>
            <option value="data_desc">Mais recentes</option>
            <option value="valor_desc">Maior valor</option>
            <option value="valor_asc">Menor valor</option>
            <option value="razao_desc">Mais fora do padrão</option>
          </select>
        </div>
        {algumFiltro && (
          <div className="campo">
            <button
              type="button"
              className="botao"
              onClick={() => {
                setBusca('')
                setFc({ ordenar: fc.ordenar })
              }}
            >
              Limpar
            </button>
          </div>
        )}
      </form>

      {fc.fornecedor && <CardFornecedor ni={fc.fornecedor} filtros={filtros} onRemover={() => muda('fornecedor', '')} />}

      <section className="card" aria-label="Lista de contratos" aria-busy={isFetching}>
        <div className="lista-topo">
          <p className="lista-contagem" aria-live="polite">
            {isLoading ? 'Carregando…' : total ? `${num(de)}–${num(ate)} de ${num(total)} registros` : ''}
          </p>
        </div>

        {error ? (
          <p className="estado erro">Não foi possível carregar: {(error as Error).message}</p>
        ) : !isLoading && itens.length === 0 ? (
          <p className="estado">Nenhum contrato encontrado para os filtros selecionados.</p>
        ) : (
          <>
            <div className="tabela-wrap tabela-contratos">
              <table>
                <caption className="sr-only">Contratos</caption>
                <thead>
                  <tr>
                    <th>
                      <button className="th-ordem" onClick={() => muda('ordenar', 'data_desc')} aria-label="Ordenar por mais recentes">
                        Publicação <IconeOrdem ativo={ordem === 'data_desc'} desc />
                      </button>
                    </th>
                    <th>Órgão</th>
                    <th>Fornecedor</th>
                    <th>Objeto</th>
                    <th className="n">
                      <button className="th-ordem" onClick={alternarValor} aria-label="Ordenar por valor">
                        Valor <IconeOrdem ativo={ordem.startsWith('valor')} desc={ordem === 'valor_desc'} />
                      </button>
                    </th>
                    <th>Situação</th>
                    <th>
                      <button className="th-ordem" onClick={() => muda('ordenar', 'razao_desc')} aria-label="Ordenar pelos mais fora do padrão">
                        Indicador <IconeOrdem ativo={ordem === 'razao_desc'} desc />
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {itens.map((c) => (
                    <LinhaContrato key={c.id} c={c} onAbrir={() => setAberto(c.id)} />
                  ))}
                </tbody>
              </table>
            </div>

            <ul className="cards-contratos">
              {itens.map((c) => (
                <li key={c.id}>
                  <button className="card-contrato" onClick={() => setAberto(c.id)}>
                    <span className="cc-topo">
                      <strong>{brlTotal(c.valor_global ?? 0)}</strong>
                      <span>{dataBR(c.data_publicacao)}</span>
                    </span>
                    <span className="cc-orgao">{nomeLegivel(c.orgao.nome)}</span>
                    <span className="cc-objeto">{c.objeto}</span>
                    <span className="cc-forn">{nomeLegivel(c.fornecedor.nome)}</span>
                    <span className="cc-selos">
                      <SeloSituacao situacao={c.situacao} />
                      <SeloIndicador indicador={c.indicador} tipo={c.tipo} compacto />
                    </span>
                  </button>
                </li>
              ))}
            </ul>

            <nav className="paginacao" aria-label="Paginação">
              <button className="botao" disabled={pagina <= 1} onClick={() => setFc((f) => ({ ...f, pagina: pagina - 1 }))}>
                <ChevronLeft size={16} aria-hidden /> Anterior
              </button>
              <span>
                Página {num(pagina)} de {num(paginas)}
              </span>
              <button className="botao" disabled={pagina >= paginas} onClick={() => setFc((f) => ({ ...f, pagina: pagina + 1 }))}>
                Próxima <ChevronRight size={16} aria-hidden />
              </button>
            </nav>
          </>
        )}
      </section>

      {aberto && (
        <DetalheContrato
          id={aberto}
          onFechar={() => setAberto(null)}
          onFornecedor={(cnpj) => {
            setAberto(null)
            setBusca('')
            setFc({ fornecedor: cnpj, ordenar: fc.ordenar })
            window.scrollTo(0, 0)
          }}
        />
      )}
    </>
  )
}

function LinhaContrato({ c, onAbrir }: { c: ContratoResumo; onAbrir: () => void }) {
  return (
    <tr className="linha-clicavel" onClick={onAbrir}>
      <td className="nowrap">{dataBR(c.data_publicacao)}</td>
      <td>
        <div className="cel-principal">{nomeLegivel(c.orgao.nome)}</div>
        <div className="cel-secundaria">{c.municipio}</div>
      </td>
      <td>
        <div className="cel-principal">{nomeLegivel(c.fornecedor.nome)}</div>
      </td>
      <td className="cel-objeto">
        <button className="link-objeto" onClick={(e) => { e.stopPropagation(); onAbrir() }} title="Ver detalhes do contrato">
          {c.objeto}
        </button>
        {c.link_pncp && (
          <a className="cel-secundaria link-pncp" href={c.link_pncp} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
            {c.tipo} {c.numero_contrato} <ExternalLink size={12} aria-label="(abre o PNCP em nova aba)" />
          </a>
        )}
      </td>
      <td className="n" title={brlTotal(c.valor_global ?? 0)}>
        {brl(c.valor_global ?? 0)}
      </td>
      <td>
        <SeloSituacao situacao={c.situacao} />
      </td>
      <td>
        <SeloIndicador indicador={c.indicador} tipo={c.tipo} compacto />
      </td>
    </tr>
  )
}
