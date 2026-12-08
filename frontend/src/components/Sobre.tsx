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
        <h2>Indicador de preço fora do padrão</h2>
        <p>
          O indicador compara o <strong>preço unitário</strong> de cada item contratado (por exemplo, o quilo da beterraba ou a
          cadeira de longarina) com o preço de <strong>itens equivalentes</strong> em outras licitações de Rondônia. Assim, um
          contrato grande não parece fora do padrão só por comprar mais.
        </p>
        <ol>
          <li>
            Os itens e os preços vencedores (homologados) vêm das licitações publicadas no PNCP. Os itens de um contrato são os que
            o fornecedor do contrato venceu na licitação de origem.
          </li>
          <li>
            Itens equivalentes têm a <strong>mesma unidade de medida</strong> e o mesmo código de catálogo ou uma descrição
            parecida <strong>com os mesmos números</strong> (dosagem, capacidade, medidas). Remédios de 25 mg e de 100 mg, por
            exemplo, não são comparados entre si.
          </li>
          <li>
            Só há comparação quando existem preços de pelo menos <strong>5 outras licitações</strong> e eles não variam demais
            entre si. Serviços medidos por &quot;unidade&quot; ou &quot;serviço&quot;, e descrições genéricas como
            &quot;Seringa&quot;, não são comparados, porque a mesma palavra pode significar coisas muito diferentes.
          </li>
          <li>
            A comparação usa a mediana e o desvio absoluto mediano dos preços em escala logarítmica.{' '}
            <strong>Acima do padrão:</strong> preço estatisticamente distante (z robusto acima de 3,5) e pelo menos 2 vezes a
            mediana. <strong>Muito acima:</strong> z robusto acima de 5 e pelo menos 4 vezes a mediana. O contrato recebe o nível
            do seu item mais fora do padrão.
          </li>
        </ol>
        <p className="nota-preliminar">
          <strong>Contratos sem itens comparáveis</strong> continuam sendo comparados, de forma preliminar, pelo{' '}
          <em>valor total</em> com contratos de objeto semelhante. Essa comparação não considera a quantidade e aparece marcada
          como preliminar. A cobertura por preço unitário aumenta à medida que mais meses são coletados.
        </p>
        <p>
          <strong>Importante:</strong> o indicador não aponta irregularidade. Um preço fora do padrão pode ter explicação
          legítima (especificação superior, marca, local de entrega, urgência, quantidade pequena) ou ser erro de cadastro no
          PNCP. Ele serve como ponto de partida para quem quer analisar os contratos.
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
