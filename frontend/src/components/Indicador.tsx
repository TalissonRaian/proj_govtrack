import { AlertTriangle, CheckCircle2, CircleDashed, CircleOff, Clock, MinusCircle, OctagonAlert, XCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Indicador, NivelIndicador, SituacaoContrato } from '../api'
import { explicarIndicador } from '../indicador'

const NIVEIS: Record<NivelIndicador, { texto: string; classe: string; icone: ReactNode }> = {
  normal: { texto: 'Dentro do padrão', classe: 'neutro', icone: <CheckCircle2 size={14} /> },
  acima: { texto: 'Acima do padrão', classe: 'atencao', icone: <AlertTriangle size={14} /> },
  muito_acima: { texto: 'Muito acima do padrão', classe: 'alta', icone: <OctagonAlert size={14} /> },
  sem_base: { texto: 'Sem base de comparação', classe: 'apagado', icone: <MinusCircle size={14} /> },
  nao_informado: { texto: 'Valor não informado', classe: 'apagado', icone: <CircleOff size={14} /> },
}

const SITUACOES: Record<SituacaoContrato, { texto: string; classe: string; icone: ReactNode }> = {
  vigente: { texto: 'Vigente', classe: 'positivo', icone: <CheckCircle2 size={14} /> },
  vencendo: { texto: 'Vence em até 30 dias', classe: 'atencao', icone: <Clock size={14} /> },
  encerrado: { texto: 'Encerrado', classe: 'apagado', icone: <XCircle size={14} /> },
  sem_vigencia: { texto: 'Sem vigência informada', classe: 'apagado', icone: <CircleDashed size={14} /> },
}

export function SeloIndicador({ indicador, tipo, compacto }: { indicador: Indicador; tipo?: string | null; compacto?: boolean }) {
  const n = NIVEIS[indicador.nivel]
  return (
    <span className={`selo ${n.classe}${compacto ? ' compacto' : ''}`} title={explicarIndicador(indicador, tipo)}>
      {n.icone}
      {n.texto}
    </span>
  )
}

export function SeloSituacao({ situacao }: { situacao: SituacaoContrato }) {
  const s = SITUACOES[situacao]
  return (
    <span className={`selo ${s.classe} compacto`}>
      {s.icone}
      {s.texto}
    </span>
  )
}

/** Selo compacto do nível de um item, com a razão em relação à mediana (ex.: "Acima do padrão · 2,3×"). */
export function SeloNivel({ nivel, razao }: { nivel: NivelIndicador; razao: number | null }) {
  const n = NIVEIS[nivel]
  const curto: Record<NivelIndicador, string> = {
    normal: 'No padrão',
    acima: 'Acima',
    muito_acima: 'Muito acima',
    sem_base: 'Sem base',
    nao_informado: 'Sem valor',
  }
  const texto = curto[nivel]
  return (
    <span className={`selo ${n.classe} compacto`} title={n.texto}>
      {n.icone}
      {texto}
      {razao !== null && nivel !== 'sem_base' ? ` · ${razao.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}×` : ''}
    </span>
  )
}
