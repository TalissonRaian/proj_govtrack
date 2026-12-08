import { useState, type ReactNode } from 'react'

interface Props {
  titulo: string
  subtitulo?: string
  acoes?: ReactNode
  className?: string
  /** Conteúdo gráfico e versão em tabela (acessibilidade): o usuário alterna entre os dois. */
  grafico: ReactNode
  tabela?: ReactNode
  carregando?: boolean
  erro?: Error | null
  vazio?: boolean
}

export function Card({ titulo, subtitulo, acoes, className, grafico, tabela, carregando, erro, vazio }: Props) {
  const [verTabela, setVerTabela] = useState(false)
  let corpo: ReactNode
  if (erro) corpo = <p className="estado erro">Não foi possível carregar: {erro.message}</p>
  else if (carregando) corpo = <p className="estado">Carregando…</p>
  else if (vazio) corpo = <p className="estado">Nenhum dado para os filtros selecionados.</p>
  else corpo = verTabela && tabela ? <div className="tabela-wrap">{tabela}</div> : grafico

  return (
    <section className={`card ${className ?? ''}`} aria-label={titulo}>
      <div className="card-topo">
        <div>
          <h2>{titulo}</h2>
          {subtitulo && <p>{subtitulo}</p>}
        </div>
        <div className="card-acoes">
          {acoes}
          {tabela && (
            <button className="link-botao" onClick={() => setVerTabela((v) => !v)} aria-pressed={verTabela}>
              {verTabela ? 'Ver gráfico' : 'Ver tabela'}
            </button>
          )}
        </div>
      </div>
      {corpo}
    </section>
  )
}

export function Segmentado<T extends string>({
  opcoes,
  valor,
  onChange,
  rotulo,
}: {
  opcoes: { valor: T; texto: string }[]
  valor: T
  onChange: (v: T) => void
  rotulo: string
}) {
  return (
    <div className="segmentado" role="group" aria-label={rotulo}>
      {opcoes.map((o) => (
        <button key={o.valor} aria-pressed={o.valor === valor} onClick={() => onChange(o.valor)}>
          {o.texto}
        </button>
      ))}
    </div>
  )
}
