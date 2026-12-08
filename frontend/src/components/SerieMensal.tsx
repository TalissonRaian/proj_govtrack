import { useSerieMensal, type Filtros } from '../api'
import { brl, brlTotal, mesCurto, num } from '../format'
import { Card } from './Card'
import { ColumnChart } from './ColumnChart'

export function SerieMensal({ filtros }: { filtros: Filtros }) {
  const { data, isLoading, error } = useSerieMensal(filtros)
  const serie = data ?? []
  return (
    <Card
      className="largo"
      titulo="Valor contratado por mês"
      subtitulo={
        serie.length === 1
          ? 'Por enquanto só há um mês coletado; a evolução aparece conforme novos meses forem carregados'
          : 'Soma do valor global dos contratos, pelo mês de publicação no PNCP'
      }
      carregando={isLoading}
      erro={error}
      vazio={serie.length === 0}
      grafico={
        <ColumnChart
          descricao="Valor contratado por mês"
          formatarEixo={brl}
          formatarRotulo={brl}
          colunas={serie.map((m) => ({
            chave: m.mes,
            rotulo: mesCurto(m.mes),
            valor: m.contratos_valor,
            dica: (
              <>
                <strong>{mesCurto(m.mes)}</strong>
                <div>
                  {brlTotal(m.contratos_valor)} · {num(m.contratos_qtd)} contratos
                </div>
                <div>{num(m.contratacoes_qtd)} licitações publicadas</div>
              </>
            ),
          }))}
        />
      }
      tabela={
        <table>
          <caption className="sr-only">Valor contratado por mês</caption>
          <thead>
            <tr>
              <th>Mês</th>
              <th className="n">Contratos</th>
              <th className="n">Valor contratado</th>
              <th className="n">Licitações</th>
              <th className="n">Valor estimado</th>
            </tr>
          </thead>
          <tbody>
            {serie.map((m) => (
              <tr key={m.mes}>
                <td>{mesCurto(m.mes)}</td>
                <td className="n">{num(m.contratos_qtd)}</td>
                <td className="n">{brlTotal(m.contratos_valor)}</td>
                <td className="n">{num(m.contratacoes_qtd)}</td>
                <td className="n">{brlTotal(m.contratacoes_valor)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    />
  )
}
