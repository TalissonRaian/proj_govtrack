import { useEffect, useMemo, useState } from 'react'
import { FileSearch, Info, LayoutDashboard, MapPin } from 'lucide-react'
import { useOpcoes, useResumo, type Filtros } from './api'
import { CardAtipicos } from './components/CardAtipicos'
import { Contratos } from './components/Contratos'
import { FiltrosBarra } from './components/FiltrosBarra'
import { Numeros } from './components/Numeros'
import { Ranking } from './components/Rankings'
import { SerieMensal } from './components/SerieMensal'
import { Sobre } from './components/Sobre'
import { dataBR } from './format'
import { gravarParams } from './url'

type Pagina = 'painel' | 'contratos' | 'sobre'
const CAMPOS: (keyof Filtros)[] = ['inicio', 'fim', 'municipio', 'orgao', 'esfera']

/** Filtros ficam na URL (?inicio=...&municipio=...) para que o link possa ser compartilhado. */
function lerFiltrosDaUrl(): Filtros {
  const qs = new URLSearchParams(window.location.search)
  const f: Filtros = {}
  for (const c of CAMPOS) {
    const v = qs.get(c)
    if (v) (f as Record<string, string>)[c] = v
  }
  return f
}

function usePagina(): Pagina {
  const ler = (): Pagina => {
    const h = window.location.hash
    return h === '#sobre' ? 'sobre' : h === '#contratos' ? 'contratos' : 'painel'
  }
  const [pagina, setPagina] = useState<Pagina>(ler)
  useEffect(() => {
    const ao = () => {
      setPagina(ler())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', ao)
    return () => window.removeEventListener('hashchange', ao)
  }, [])
  return pagina
}

export default function App() {
  const pagina = usePagina()
  const { data: opcoes } = useOpcoes()
  // Padrão: meses completos que contêm os dados (ex.: 01/11 a 30/11), não só do 1º ao último dia publicado
  const padrao: Filtros = useMemo(() => {
    const { inicio, fim } = opcoes?.periodo ?? {}
    if (!inicio || !fim) return {}
    const [a, m] = fim.split('-').map(Number)
    const ultimoDia = new Date(Date.UTC(a, m, 0)).getUTCDate()
    return { inicio: `${inicio.slice(0, 7)}-01`, fim: `${fim.slice(0, 7)}-${String(ultimoDia).padStart(2, '0')}` }
  }, [opcoes])
  const [doUsuario, setDoUsuario] = useState<Filtros | null>(() => {
    const f = lerFiltrosDaUrl()
    return Object.keys(f).length ? f : null
  })
  const filtros = doUsuario ?? padrao
  const pronto = !!opcoes || doUsuario !== null

  // grava só os filtros comuns; os parâmetros da página de contratos são preservados
  useEffect(() => {
    gravarParams(Object.fromEntries(CAMPOS.map((c) => [c, doUsuario?.[c]])))
  }, [doUsuario])

  const { data: resumo, isLoading } = useResumo(filtros)

  return (
    <>
      <a className="sr-only" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topo">
        <div className="container">
          <a className="marca" href="#" aria-label="Govtrack: página inicial">
            <span className="marca-icone">
              <img src="/marca/govtrack-icone.png" alt="" width={34} height={34} />
            </span>
            <span className="marca-nome" aria-hidden>
              Gov<span>track</span>
            </span>
            <span className="marca-desc">Inteligência e Monitoramento de Contratos Públicos</span>
          </a>
          <span className="uf">
            <MapPin size={14} aria-hidden /> Rondônia
          </span>
          <nav className="nav" aria-label="Principal">
            <a href="#" aria-current={pagina === 'painel' ? 'page' : undefined}>
              <LayoutDashboard size={16} aria-hidden /> Painel
            </a>
            <a href="#contratos" aria-current={pagina === 'contratos' ? 'page' : undefined}>
              <FileSearch size={16} aria-hidden /> Contratos
            </a>
            <a href="#sobre" aria-current={pagina === 'sobre' ? 'page' : undefined}>
              <Info size={16} aria-hidden /> Sobre os dados
            </a>
          </nav>
        </div>
      </header>

      <main id="conteudo" className="container">
        {pagina === 'sobre' ? (
          <Sobre />
        ) : pagina === 'contratos' ? (
          pronto && <Contratos filtros={filtros} padrao={padrao} opcoes={opcoes} onFiltros={setDoUsuario} />
        ) : (
          <>
            <div className="titulo-pagina">
              <h1>Contratações públicas em Rondônia</h1>
              <p>
                Licitações e contratos de órgãos municipais, estaduais e federais em Rondônia, publicados no PNCP
                {filtros.inicio && filtros.fim ? ` entre ${dataBR(filtros.inicio)} e ${dataBR(filtros.fim)}` : ''}.
              </p>
            </div>

            <FiltrosBarra filtros={filtros} opcoes={opcoes} onChange={setDoUsuario} padrao={padrao} />

            {pronto && (
              <>
                <Numeros resumo={resumo} carregando={isLoading} />
                <div className="grade">
                  <CardAtipicos filtros={filtros} />
                  <SerieMensal filtros={filtros} />
                  <Ranking tipo="orgaos" filtros={filtros} />
                  <Ranking tipo="fornecedores" filtros={filtros} />
                  <Ranking tipo="municipios" filtros={filtros} />
                  <Ranking tipo="modalidades" filtros={filtros} />
                </div>
              </>
            )}
          </>
        )}
      </main>

      <footer className="rodape">
        <div className="container">
          <span className="slogan">
            Do dado público à <em>informação estratégica.</em>
          </span>
          <span>
            Dados públicos do{' '}
            <a href="https://pncp.gov.br" target="_blank" rel="noreferrer">
              PNCP
            </a>
            , informados pelos próprios órgãos. <a href="#sobre">Saiba como os números são calculados</a>.
          </span>
        </div>
      </footer>
    </>
  )
}
