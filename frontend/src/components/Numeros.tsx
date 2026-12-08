import type { ReactNode } from 'react'
import { Building2, FileText, Gavel, Megaphone, Users, Wallet } from 'lucide-react'
import type { Resumo } from '../api'
import { brl, brlTotal, num } from '../format'

function Tile({
  icone,
  rotulo,
  valor,
  nota,
  heroi,
  titulo,
}: {
  icone: ReactNode
  rotulo: string
  valor: string
  nota?: string
  heroi?: boolean
  titulo?: string
}) {
  return (
    <div className={`tile${heroi ? ' heroi' : ''}`}>
      <div className="tile-cabeca">
        <span className="tile-icone" aria-hidden>
          {icone}
        </span>
        <span className="tile-rotulo">{rotulo}</span>
      </div>
      <div className="tile-valor" title={titulo}>
        {valor}
      </div>
      {nota && <div className="tile-nota">{nota}</div>}
    </div>
  )
}

export function Numeros({ resumo, carregando }: { resumo?: Resumo; carregando: boolean }) {
  const v = (n: number | undefined, f: (x: number) => string) => (carregando || n === undefined ? '–' : f(n))
  const tam = 18
  return (
    <section className="numeros" aria-label="Números do período" aria-busy={carregando}>
      <Tile
        heroi
        icone={<Wallet size={tam} />}
        rotulo="Valor contratado"
        valor={v(resumo?.contratos.valor_global, brl)}
        titulo={resumo ? brlTotal(resumo.contratos.valor_global) : undefined}
        nota="Soma do valor global dos contratos publicados no período"
      />
      <Tile icone={<FileText size={tam} />} rotulo="Contratos" valor={v(resumo?.contratos.qtd, num)} />
      <Tile icone={<Users size={tam} />} rotulo="Fornecedores" valor={v(resumo?.contratos.fornecedores, num)} />
      <Tile icone={<Building2 size={tam} />} rotulo="Órgãos que contrataram" valor={v(resumo?.contratos.orgaos, num)} />
      <Tile
        icone={<Gavel size={tam} />}
        rotulo="Licitações publicadas"
        valor={v(resumo?.contratacoes.qtd, num)}
        nota={`Estimado: ${v(resumo?.contratacoes.valor_estimado, brl)}`}
      />
      <Tile
        icone={<Megaphone size={tam} />}
        rotulo="Licitações abertas agora"
        valor={v(resumo?.propostas_abertas, num)}
        nota="Recebendo propostas hoje"
      />
    </section>
  )
}
