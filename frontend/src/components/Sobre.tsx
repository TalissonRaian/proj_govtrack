import { useOpcoes, useSaude } from '../api'
import { dataBR } from '../format'

export function Sobre() {
  const { data: saude } = useSaude()
  const { data: opcoes } = useOpcoes()
  const ultima = saude?.ultima_carga ? new Date(saude.ultima_carga).toLocaleString('pt-BR') : '–'

  return (
    <div className="sobre">
      <img
        className="logo-completa"
        src="/marca/govtrack-logo.webp"
        alt="Govtrack: Inteligência e Monitoramento de Contratos Públicos"
        width={1200}
        height={336}
      />
      <div className="titulo-pagina">
        <h1>Sobre os dados</h1>
        <p>De onde vêm os números, como são calculados e quais são as limitações.</p>
      </div>

      <section>
        <h2>Fonte</h2>
        <p>
          Todos os dados vêm da API pública de consulta do{' '}
          <a href="https://pncp.gov.br" target="_blank" rel="noreferrer">
            Portal Nacional de Contratações Públicas (PNCP)
          </a>
          , onde órgãos de todas as esferas são obrigados a publicar licitações e contratos (Lei 14.133/2021).
        </p>
        <dl>
          <dt>Abrangência</dt>
          <dd>Órgãos e unidades localizados em Rondônia (municipais, estaduais e federais)</dd>
          <dt>Período disponível</dt>
          <dd>
            {dataBR(opcoes?.periodo.inicio)} a {dataBR(opcoes?.periodo.fim)}
          </dd>
          <dt>Última atualização</dt>
          <dd>{ultima}</dd>
        </dl>
      </section>

      <section>
        <h2>Como os números são calculados</h2>
        <ul>
          <li>
            <strong>Período:</strong> considera a <em>data de publicação no PNCP</em>, que pode ser alguns dias depois da
            assinatura do contrato.
          </li>
          <li>
            <strong>Valor contratado:</strong> soma do <em>valor global</em> informado em cada contrato, incluindo empenhos.
          </li>
          <li>
            <strong>Município:</strong> local da unidade que fez a contratação, não do fornecedor.
          </li>
          <li>
            <strong>Modalidade:</strong> o PNCP não informa a modalidade nos contratos; por isso o ranking por modalidade
            usa as licitações publicadas e seu valor estimado.
          </li>
          <li>
            <strong>Licitações abertas agora:</strong> licitações recebendo propostas na data da última atualização,
            independentemente do período escolhido.
          </li>
        </ul>
      </section>

      <section id="indicador">
        <h2>Indicador de valor fora do padrão</h2>
        <p className="nota-preliminar">
          <strong>Versão preliminar.</strong> O indicador atual compara o <em>valor total</em> do contrato e, por isso, não
          considera a quantidade contratada: um contrato grande pode parecer fora do padrão só por comprar mais. Estamos
          desenvolvendo a comparação pelo <em>preço unitário de cada item</em> (por exemplo, o preço do quilo de arroz), usando os
          itens e resultados das licitações publicados no PNCP.
        </p>
        <p>
          Cada contrato é comparado com outros de <strong>objeto semelhante</strong>, para destacar valores muito distantes do
          habitual. O cálculo é refeito a cada atualização dos dados.
        </p>
        <ol>
          <li>
            O objeto do contrato é classificado em uma categoria (por exemplo, <em>Medicamentos</em>, <em>Gêneros alimentícios</em>,{' '}
            <em>Obras</em>) a partir de palavras-chave do texto.
          </li>
          <li>
            Contratos e empenhos são comparados separadamente, desde que haja pelo menos 10 registros; senão, a comparação usa a
            categoria inteira. Com menos de 10, ou sem categoria, o contrato fica como <em>sem base de comparação</em>.
          </li>
          <li>
            Como valores de contratos variam muito (quantidade, prazo), a comparação é feita em escala logarítmica, usando a
            mediana e o desvio absoluto mediano, medidas pouco afetadas por valores extremos.
          </li>
          <li>
            <strong>Acima do padrão:</strong> valor estatisticamente distante do grupo (z robusto acima de 3,5) <em>e</em> pelo
            menos 5 vezes a mediana. <strong>Muito acima do padrão:</strong> z robusto acima de 5 <em>e</em> pelo menos 20 vezes a
            mediana.
          </li>
        </ol>
        <p>
          <strong>Importante:</strong> o indicador não aponta irregularidade. Um valor fora do padrão pode ter explicação
          legítima (quantidade maior, prazo longo, escopo diferente) ou ser erro de cadastro no PNCP. Ele serve como ponto de
          partida para quem quer analisar os contratos.
        </p>
      </section>

      <section>
        <h2>Limitações</h2>
        <ul>
          <li>
            Os dados são publicados pelos próprios órgãos. Erros de digitação (valores zerados ou muito altos) aparecem
            aqui como foram informados.
          </li>
          <li>
            A lista de órgãos de Rondônia é montada a partir das licitações publicadas. Órgãos que só publicaram contratos,
            sem nenhuma licitação no período coletado, ainda podem estar de fora.
          </li>
          <li>Nem todo órgão já publica tudo no PNCP; a ausência de um contrato aqui não significa que ele não exista.</li>
        </ul>
      </section>

      <section>
        <h2>Privacidade</h2>
        <p>
          Os dados de contratações são públicos. Ainda assim, o CPF de fornecedores pessoa física é exibido parcialmente
          mascarado, conforme a LGPD. O Govtrack não exige cadastro e não coleta dados de quem o visita.
        </p>
      </section>
    </div>
  )
}
