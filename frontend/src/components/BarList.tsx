import type { ReactNode } from 'react'

export interface ItemBarra {
  chave: string
  nome: string
  medida: number
  /** Texto na ponta da barra */
  rotuloValor: string
  /** Conteúdo extra da dica (hover/foco) */
  dica?: ReactNode
  /** Link opcional no nome (ex.: contratos do fornecedor) */
  href?: string
}

/** Lista de barras horizontais (uma série). Cada linha recebe foco e mostra uma dica. */
export function BarList({ itens, descricao }: { itens: ItemBarra[]; descricao: string }) {
  const max = Math.max(...itens.map((i) => i.medida), 0)
  return (
    <ol className="barras" aria-label={descricao}>
      {itens.map((item, idx) => {
        const p = max > 0 ? item.medida / max : 0
        return (
          <li key={item.chave} className="barra-linha" tabIndex={0} aria-label={`${idx + 1}. ${item.nome}: ${item.rotuloValor}`}>
            <div className="barra-rotulo">
              <span className="pos" aria-hidden>
                {idx + 1}
              </span>
              {item.href ? (
                <a className="nome" href={item.href} title={`Ver contratos de ${item.nome}`}>
                  {item.nome}
                </a>
              ) : (
                <span className="nome" title={item.nome}>
                  {item.nome}
                </span>
              )}
            </div>
            <div className="barra-trilho" aria-hidden>
              <div className="barra" style={{ ['--p' as string]: p }} />
              <span className="barra-valor">{item.rotuloValor}</span>
            </div>
            <div className="dica" role="tooltip">
              <strong>{item.nome}</strong>
              {item.dica}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
