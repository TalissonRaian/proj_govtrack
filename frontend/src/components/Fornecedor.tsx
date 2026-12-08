import { useEffect, useId, useRef, useState } from 'react'
import { Building, X } from 'lucide-react'
import { useBuscaFornecedores, useResumoFornecedor, type Filtros, type FornecedorSugestao } from '../api'
import { brl, brlTotal, cnpj as formatarCnpj, dataBR, nomeLegivel, num } from '../format'

/**
 * Campo "Fornecedor (nome ou CNPJ)" com sugestões (combobox acessível).
 * Pessoa jurídica: filtra pelo CNPJ. Pessoa física: filtra pelo nome (o CPF não é buscável).
 */
export function BuscaFornecedor({
  onCnpj,
  onNome,
}: {
  onCnpj: (cnpj: string) => void
  onNome: (nome: string) => void
}) {
  const [texto, setTexto] = useState('')
  const [atrasado, setAtrasado] = useState('')
  const [aberto, setAberto] = useState(false)
  const [ativo, setAtivo] = useState(-1)
  const idLista = useId()
  const caixa = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const t = setTimeout(() => setAtrasado(texto.trim()), 300)
    return () => clearTimeout(t)
  }, [texto])

  const { data, isFetching } = useBuscaFornecedores(atrasado)
  const sugestoes = atrasado.length >= 3 ? data ?? [] : []

  useEffect(() => {
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && setAberto(false)
    document.addEventListener('mousedown', fora)
    return () => document.removeEventListener('mousedown', fora)
  }, [])

  const escolher = (s: FornecedorSugestao) => {
    if (s.filtravel && s.ni) onCnpj(s.ni)
    else if (s.nome) onNome(s.nome)
    setTexto('')
    setAberto(false)
    setAtivo(-1)
  }

  const tecla = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setAberto(true)
      setAtivo((a) => Math.min(a + 1, sugestoes.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setAtivo((a) => Math.max(a - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      if (ativo >= 0 && sugestoes[ativo]) escolher(sugestoes[ativo])
      else {
        const digitos = texto.replace(/\D/g, '')
        if (digitos.length === 14 && !/[^\d\s./-]/.test(texto)) onCnpj(digitos)
      }
    } else if (e.key === 'Escape') {
      setAberto(false)
    }
  }

  return (
    <div className="campo campo-fornecedor" ref={caixa}>
      <label htmlFor={`${idLista}-input`}>Fornecedor</label>
      <div className="input-icone">
        <Building size={16} aria-hidden />
        <input
          id={`${idLista}-input`}
          type="search"
          role="combobox"
          aria-expanded={aberto && sugestoes.length > 0}
          aria-controls={idLista}
          aria-autocomplete="list"
          aria-activedescendant={ativo >= 0 ? `${idLista}-${ativo}` : undefined}
          placeholder="Nome ou CNPJ"
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value)
            setAberto(true)
            setAtivo(-1)
          }}
          onFocus={() => setAberto(true)}
          onKeyDown={tecla}
        />
      </div>
      {aberto && atrasado.length >= 3 && (
        <ul className="sugestoes" role="listbox" id={idLista}>
          {isFetching && sugestoes.length === 0 && <li className="sugestao-vazia">Buscando…</li>}
          {!isFetching && sugestoes.length === 0 && <li className="sugestao-vazia">Nenhum fornecedor encontrado</li>}
          {sugestoes.map((s, i) => (
            <li
              key={`${s.ni}-${i}`}
              id={`${idLista}-${i}`}
              role="option"
              aria-selected={i === ativo}
              className={i === ativo ? 'ativo' : undefined}
              onMouseDown={(e) => {
                e.preventDefault()
                escolher(s)
              }}
              onMouseEnter={() => setAtivo(i)}
            >
              <span className="sug-nome">{nomeLegivel(s.nome)}</span>
              <span className="sug-info">
                {s.tipo_pessoa === 'PF' ? `Pessoa física · ${s.ni}` : `CNPJ ${formatarCnpj(s.ni)}`} · {num(s.qtd)}{' '}
                {s.qtd === 1 ? 'contrato' : 'contratos'} · {brl(s.valor ?? 0)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** Card com o resumo do fornecedor filtrado, acima da lista de contratos. */
export function CardFornecedor({ ni, filtros, onRemover }: { ni: string; filtros: Filtros; onRemover: () => void }) {
  const { data, isLoading, error } = useResumoFornecedor(ni, filtros)
  return (
    <section className="card card-fornecedor" aria-label="Fornecedor selecionado">
      <div className="card-topo">
        <div>
          <p className="gaveta-sobre">Fornecedor</p>
          <h2>{data ? nomeLegivel(data.nome) : isLoading ? 'Carregando…' : formatarCnpj(ni)}</h2>
          <p>CNPJ {formatarCnpj(ni)}</p>
        </div>
        <button className="botao" onClick={onRemover}>
          <X size={15} aria-hidden /> Remover filtro
        </button>
      </div>
      {error ? (
        <p className="estado erro">Não foi possível carregar: {(error as Error).message}</p>
      ) : data ? (
        <div className="forn-grade">
          <div className="forn-numeros">
            <div>
              <span>Valor contratado</span>
              <strong>{brlTotal(data.valor ?? 0)}</strong>
            </div>
            <div>
              <span>Contratos</span>
              <strong>{num(data.qtd)}</strong>
            </div>
            <div>
              <span>Órgãos contratantes</span>
              <strong>{num(data.orgaos)}</strong>
            </div>
            <div>
              <span>Municípios</span>
              <strong>{num(data.municipios)}</strong>
            </div>
            <div>
              <span>Fora do padrão</span>
              <strong>{num(data.fora_padrao)}</strong>
            </div>
            {data.inicio && (
              <div>
                <span>Período</span>
                <strong className="menor">
                  {dataBR(data.inicio)} a {dataBR(data.fim)}
                </strong>
              </div>
            )}
          </div>
          {data.principais_orgaos.length > 0 && (
            <div>
              <h3 className="forn-subtitulo">Principais órgãos contratantes</h3>
              <ol className="forn-orgaos">
                {data.principais_orgaos.map((o) => (
                  <li key={o.cnpj}>
                    <span>{nomeLegivel(o.nome)}</span>
                    <span className="cel-secundaria">
                      {num(o.qtd)} · {brl(o.valor ?? 0)}
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      ) : null}
    </section>
  )
}

