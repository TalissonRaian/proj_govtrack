import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

export interface Coluna {
  chave: string
  rotulo: string
  valor: number
  dica: ReactNode
}

const ALTURA = 220
const MARGEM = { topo: 20, direita: 8, baixo: 28, esquerda: 56 }

/** Passo "redondo" (1, 2 ou 5 × 10^n) para ~4 divisões do eixo, e os ticks correspondentes. */
function escala(maxDado: number) {
  if (maxDado <= 0) return { max: 1, ticks: [0, 1] }
  const bruto = maxDado / 4
  const exp = 10 ** Math.floor(Math.log10(bruto))
  const f = bruto / exp
  const passo = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * exp
  const n = Math.ceil(maxDado / passo)
  return { max: n * passo, ticks: Array.from({ length: n + 1 }, (_, i) => i * passo) }
}

/** Gráfico de colunas de uma série (ex.: valor contratado por mês), com dica no hover/foco. */
export function ColumnChart({
  colunas,
  formatarEixo,
  formatarRotulo,
  descricao,
}: {
  colunas: Coluna[]
  formatarEixo: (v: number) => string
  formatarRotulo: (v: number) => string
  descricao: string
}) {
  const [ativa, setAtiva] = useState<number | null>(null)
  // Desenha na largura real do contêiner (sem esticar o SVG), para textos e colunas manterem o tamanho
  const ref = useRef<HTMLDivElement>(null)
  const [largura, setLargura] = useState(640)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const obs = new ResizeObserver(([e]) => setLargura(Math.max(280, Math.floor(e.contentRect.width))))
    obs.observe(el)
    return () => obs.disconnect()
  }, [])
  const areaL = largura - MARGEM.esquerda - MARGEM.direita
  const areaA = ALTURA - MARGEM.topo - MARGEM.baixo
  const { max, ticks } = escala(Math.max(...colunas.map((c) => c.valor), 0))
  const faixa = areaL / Math.max(colunas.length, 1)
  const larguraColuna = Math.min(24, faixa * 0.6)
  const y = (v: number) => MARGEM.topo + areaA - (v / max) * areaA
  const ultima = colunas.length - 1

  return (
    <div className="colunas" ref={ref} onMouseLeave={() => setAtiva(null)}>
      <svg width={largura} height={ALTURA} viewBox={`0 0 ${largura} ${ALTURA}`} role="img" aria-label={descricao}>
        {ticks.map((t) => (
          <g key={t}>
            <line
              className={t === 0 ? 'linha-base' : 'grade-linha'}
              x1={MARGEM.esquerda}
              x2={largura - MARGEM.direita}
              y1={y(t)}
              y2={y(t)}
            />
            <text className="tick" x={MARGEM.esquerda - 8} y={y(t)} dy="0.32em" textAnchor="end">
              {formatarEixo(t)}
            </text>
          </g>
        ))}
        {colunas.map((c, i) => {
          const cx = MARGEM.esquerda + faixa * i + faixa / 2
          const topo = y(c.valor)
          const h = Math.max(0, MARGEM.topo + areaA - topo)
          const r = Math.min(4, h)
          const x0 = cx - larguraColuna / 2
          const base = MARGEM.topo + areaA
          // coluna com topo arredondado (4px) e base reta
          const caminho = `M${x0},${base} V${topo + r} Q${x0},${topo} ${x0 + r},${topo} H${x0 + larguraColuna - r} Q${x0 + larguraColuna},${topo} ${x0 + larguraColuna},${topo + r} V${base} Z`
          return (
            <g key={c.chave}>
              <rect
                className="faixa"
                x={cx - faixa / 2}
                y={MARGEM.topo}
                width={faixa}
                height={areaA}
                tabIndex={0}
                aria-label={`${c.rotulo}: ${formatarRotulo(c.valor)}`}
                onMouseEnter={() => setAtiva(i)}
                onFocus={() => setAtiva(i)}
                onBlur={() => setAtiva(null)}
              />
              {h > 0 && <path className="coluna" d={caminho} pointerEvents="none" />}
              {(i === ultima || colunas.length <= 6) && (
                <text className="rotulo-valor" x={cx} y={topo - 6} textAnchor="middle" pointerEvents="none">
                  {formatarRotulo(c.valor)}
                </text>
              )}
              <text className="tick" x={cx} y={base + 18} textAnchor="middle">
                {c.rotulo}
              </text>
            </g>
          )
        })}
      </svg>
      {ativa !== null && colunas[ativa] && (
        <div
          className="dica-svg"
          role="tooltip"
          style={{
            left: MARGEM.esquerda + faixa * ativa + faixa / 2,
            top: Math.max(MARGEM.topo, y(colunas[ativa].valor) - 24),
          }}
        >
          {colunas[ativa].dica}
        </div>
      )}
    </div>
  )
}
