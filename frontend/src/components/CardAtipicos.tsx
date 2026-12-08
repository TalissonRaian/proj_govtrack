import { AlertTriangle, OctagonAlert } from 'lucide-react'
import { useAtipicosResumo, type Filtros } from '../api'
import { brl, nomeLegivel, num } from '../format'

/** Card do painel inicial: quantos contratos estão fora do padrão e os 5 mais distantes da mediana. */
export function CardAtipicos({ filtros }: { filtros: Filtros }) {
  const { data, isLoading, error } = useAtipicosResumo(filtros)
  const acima = data?.contagem.acima ?? 0
  const muito = data?.contagem.muito_acima ?? 0
  const qs = new URLSearchParams(Object.entries(filtros).filter(([, v]) => v) as [string, string][])
  const link = (extra: Record<string, string>) => {
    const p = new URLSearchParams(qs)
    for (const [k, v] of Object.entries(extra)) p.set(k, v)
    return `?${p}#contratos`
  }

  return (
    <section className="card largo" aria-label="Contratos fora do padrão">
      <div className="card-topo">
        <div>
          <h2>Contratos com valor fora do padrão</h2>
          <p>Comparação com contratos de objeto semelhante. Não indica irregularidade: é um ponto de partida para análise.</p>
          <p className="nota-preliminar">
            {data && data.por_base.itens > 0
              ? `${num(data.por_base.itens)} contratos comparados pelo preço unitário dos itens; ${num(data.por_base.valor)} ainda pelo valor total (comparação preliminar, sem quantidade). `
              : 'Versão preliminar: compara o valor total, sem considerar quantidades. Em breve, a comparação será pelo preço unitário de cada item. '}
            <a href="#sobre">Saiba mais</a>
          </p>
        </div>
        <a className="link-botao" href={link({ nivel: 'sinalizados', ordenar: 'razao_desc' })}>
          Ver todos
        </a>
      </div>
      {error ? (
        <p className="estado erro">Não foi possível carregar: {(error as Error).message}</p>
      ) : isLoading ? (
        <p className="estado">Carregando…</p>
      ) : (
        <div className="atipicos">
          <div className="atipicos-contagem">
            <a className="atipico-numero alta" href={link({ nivel: 'muito_acima', ordenar: 'razao_desc' })}>
              <OctagonAlert size={18} aria-hidden />
              <strong>{num(muito)}</strong>
              <span>muito acima do padrão</span>
            </a>
            <a className="atipico-numero atencao" href={link({ nivel: 'acima', ordenar: 'razao_desc' })}>
              <AlertTriangle size={18} aria-hidden />
              <strong>{num(acima)}</strong>
              <span>acima do padrão</span>
            </a>
          </div>
          {data && data.maiores.length > 0 ? (
            <ol className="atipicos-lista">
              {data.maiores.map((c) => (
                <li key={c.id}>
                  <a href={link({ nivel: 'sinalizados', ordenar: 'razao_desc', contrato: c.id })}>
                    <span className="al-razao">{(c.indicador.razao ?? 0).toLocaleString('pt-BR', { maximumFractionDigits: 0 })}×</span>
                    <span className="al-texto">
                      <strong>{nomeLegivel(c.orgao.nome)}</strong>
                      <span>{c.objeto}</span>
                    </span>
                    <span className="al-valor">{brl(c.valor_global ?? 0)}</span>
                  </a>
                </li>
              ))}
            </ol>
          ) : (
            <p className="estado">Nenhum contrato fora do padrão para os filtros selecionados.</p>
          )}
        </div>
      )}
    </section>
  )
}
