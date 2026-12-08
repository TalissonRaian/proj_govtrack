import type { Esfera, Filtros, Opcoes } from '../api'
import { nomeLegivel } from '../format'

interface Props {
  filtros: Filtros
  opcoes?: Opcoes
  onChange: (f: Filtros) => void
  padrao: Filtros
}

export function FiltrosBarra({ filtros, opcoes, onChange, padrao }: Props) {
  const set = (campo: keyof Filtros) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    onChange({ ...filtros, [campo]: e.target.value || undefined })

  const alterado = JSON.stringify(filtros) !== JSON.stringify(padrao)
  const min = padrao.inicio
  const max = padrao.fim

  return (
    <form className="filtros" role="search" aria-label="Filtros" onSubmit={(e) => e.preventDefault()}>
      <div className="campo">
        <label htmlFor="f-inicio">De</label>
        <input id="f-inicio" type="date" value={filtros.inicio ?? ''} min={min} max={filtros.fim ?? max} onChange={set('inicio')} />
      </div>
      <div className="campo">
        <label htmlFor="f-fim">Até</label>
        <input id="f-fim" type="date" value={filtros.fim ?? ''} min={filtros.inicio ?? min} max={max} onChange={set('fim')} />
      </div>
      <div className="campo">
        <label htmlFor="f-municipio">Município</label>
        <select id="f-municipio" value={filtros.municipio ?? ''} onChange={set('municipio')}>
          <option value="">Todos</option>
          {opcoes?.municipios.map((m) => (
            <option key={m.ibge} value={m.ibge}>
              {m.nome}
            </option>
          ))}
        </select>
      </div>
      <div className="campo">
        <label htmlFor="f-esfera">Esfera</label>
        <select id="f-esfera" value={filtros.esfera ?? ''} onChange={(e) => onChange({ ...filtros, esfera: (e.target.value || undefined) as Esfera | undefined })}>
          <option value="">Todas</option>
          <option value="M">Municipal</option>
          <option value="E">Estadual</option>
          <option value="F">Federal</option>
        </select>
      </div>
      <div className="campo">
        <label htmlFor="f-orgao">Órgão</label>
        <select id="f-orgao" value={filtros.orgao ?? ''} onChange={set('orgao')}>
          <option value="">Todos</option>
          {opcoes?.orgaos
            .filter((o) => !filtros.esfera || o.esfera === filtros.esfera)
            .map((o) => (
              <option key={o.cnpj} value={o.cnpj}>
                {nomeLegivel(o.nome)}
              </option>
            ))}
        </select>
      </div>
      <div className="campo">
        <button type="button" className="botao" onClick={() => onChange(padrao)} disabled={!alterado}>
          Limpar filtros
        </button>
      </div>
    </form>
  )
}
