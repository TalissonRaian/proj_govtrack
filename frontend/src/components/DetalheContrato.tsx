import { useEffect, useRef, type ReactNode } from 'react'
import { ExternalLink, X } from 'lucide-react'
import { useContrato } from '../api'
import { brlTotal, cnpj, dataBR, ESFERAS, nomeLegivel, num } from '../format'
import { explicarIndicador } from '../indicador'
import { SeloIndicador, SeloNivel, SeloSituacao } from './Indicador'

function Campo({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  if (children === null || children === undefined || children === '') return null
  return (
    <>
      <dt>{rotulo}</dt>
      <dd>{children}</dd>
    </>
  )
}

/** Painel lateral (ou tela cheia no celular) com os dados cadastrais de um contrato. */
export function DetalheContrato({ id, onFechar, onFornecedor }: { id: string; onFechar: () => void; onFornecedor?: (cnpj: string) => void }) {
  const { data: c, isLoading, error } = useContrato(id)
  const fechar = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    fechar.current?.focus()
    const tecla = (e: KeyboardEvent) => e.key === 'Escape' && onFechar()
    document.addEventListener('keydown', tecla)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', tecla)
      document.body.style.overflow = ''
    }
  }, [onFechar])

  return (
    <div className="gaveta-fundo" onClick={onFechar}>
      <aside className="gaveta" role="dialog" aria-modal="true" aria-labelledby="gaveta-titulo" onClick={(e) => e.stopPropagation()}>
        <header className="gaveta-topo">
          <div>
            <p className="gaveta-sobre">{c ? `${c.tipo ?? 'Contrato'} ${c.numero_contrato ?? ''}` : 'Contrato'}</p>
            <h2 id="gaveta-titulo">{c ? brlTotal(c.valor_global ?? 0) : 'Carregando…'}</h2>
          </div>
          <button ref={fechar} className="botao-icone" onClick={onFechar} aria-label="Fechar detalhes">
            <X size={20} />
          </button>
        </header>

        <div className="gaveta-corpo">
          {error && <p className="estado erro">Não foi possível carregar: {(error as Error).message}</p>}
          {isLoading && <p className="estado">Carregando…</p>}
          {c && (
            <>
              <div className="gaveta-selos">
                <SeloSituacao situacao={c.situacao} />
                <SeloIndicador indicador={c.indicador} tipo={c.tipo} />
              </div>

              <div className="gaveta-acoes">
                {c.link_pncp && (
                  <a className="botao primario" href={c.link_pncp} target="_blank" rel="noreferrer">
                    Ver contrato no PNCP <ExternalLink size={15} aria-hidden />
                  </a>
                )}
                {c.licitacao?.link_pncp && (
                  <a className="botao" href={c.licitacao.link_pncp} target="_blank" rel="noreferrer">
                    Ver licitação no PNCP <ExternalLink size={15} aria-hidden />
                  </a>
                )}
              </div>

              <section>
                <h3>Objeto</h3>
                <p className="gaveta-objeto">{c.objeto}</p>
              </section>

              <section>
                <h3>Contrato</h3>
                <dl>
                  <Campo rotulo="Tipo">{c.tipo}</Campo>
                  <Campo rotulo="Número">{c.numero_contrato}</Campo>
                  <Campo rotulo="Processo">{c.processo}</Campo>
                  <Campo rotulo="Categoria">{c.categoria_processo}</Campo>
                  <Campo rotulo="ID no PNCP">{c.id}</Campo>
                  <Campo rotulo="Publicado no PNCP">{dataBR(c.data_publicacao)}</Campo>
                  <Campo rotulo="Assinatura">{dataBR(c.data_assinatura)}</Campo>
                  <Campo rotulo="Vigência">
                    {c.vigencia_inicio || c.vigencia_fim ? `${dataBR(c.vigencia_inicio) || '?'} a ${dataBR(c.vigencia_fim) || '?'}` : null}
                  </Campo>
                </dl>
              </section>

              <section>
                <h3>Valores</h3>
                <dl>
                  <Campo rotulo="Valor global">{brlTotal(c.valor_global ?? 0)}</Campo>
                  <Campo rotulo="Valor inicial">{c.valor_inicial !== null ? brlTotal(c.valor_inicial) : null}</Campo>
                  <Campo rotulo="Valor acumulado">{c.valor_acumulado ? brlTotal(c.valor_acumulado) : null}</Campo>
                  <Campo rotulo="Parcelas">
                    {c.numero_parcelas ? `${num(c.numero_parcelas)}${c.valor_parcela ? ` × ${brlTotal(c.valor_parcela)}` : ''}` : null}
                  </Campo>
                </dl>
              </section>

              <section>
                <h3>Indicador de preço</h3>
                <p className="gaveta-explica">{explicarIndicador(c.indicador, c.tipo)}</p>
                {c.indicador.base === 'valor' && (
                  <p className="nota-preliminar">
                    <strong>Comparação preliminar:</strong> sem itens com preço unitário comparável, este contrato é comparado pelo
                    valor total, que não considera a quantidade contratada.
                  </p>
                )}
                <p className="gaveta-aviso">
                  Preços fora do padrão podem ter explicações legítimas (especificação, marca, local de entrega, urgência) ou erro de
                  cadastro, e <strong>não indicam irregularidade</strong>.
                </p>
              </section>

              {c.itens.length > 0 && (
                <section>
                  <h3>Itens e preços unitários</h3>
                  <p className="gaveta-explica">
                    Itens vencidos por este fornecedor na licitação de origem, comparados com o preço unitário de itens semelhantes (mesma
                    unidade) em outras licitações de Rondônia.
                  </p>
                  <div className="tabela-wrap">
                    <table className="tabela-itens">
                      <caption className="sr-only">Itens do contrato e preços unitários</caption>
                      <thead>
                        <tr>
                          <th>Item</th>
                          <th className="n">Qtd.</th>
                          <th className="n">Preço unit.</th>
                          <th className="n">Mediana</th>
                          <th>Comparação</th>
                        </tr>
                      </thead>
                      <tbody>
                        {c.itens.map((i) => (
                          <tr key={i.numero}>
                            <td>
                              <div className="item-desc" title={i.descricao ?? ''}>
                                {i.descricao}
                              </div>
                              <div className="cel-secundaria">{i.unidade}</div>
                            </td>
                            <td className="n">{i.quantidade !== null ? num(i.quantidade) : '–'}</td>
                            <td className="n">{i.valor_unitario !== null ? brlTotal(i.valor_unitario) : '–'}</td>
                            <td className="n">
                              {i.comparacao.mediana_unitaria !== null ? brlTotal(i.comparacao.mediana_unitaria) : '–'}
                              {i.comparacao.n_licitacoes ? (
                                <div className="cel-secundaria">{num(i.comparacao.n_licitacoes)} licitações</div>
                              ) : null}
                            </td>
                            <td>
                              <SeloNivel nivel={i.comparacao.nivel} razao={i.comparacao.razao_mediana} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              <section>
                <h3>Órgão contratante</h3>
                <dl>
                  <Campo rotulo="Órgão">{nomeLegivel(c.orgao.nome)}</Campo>
                  <Campo rotulo="CNPJ">{cnpj(c.orgao.cnpj)}</Campo>
                  <Campo rotulo="Esfera">{c.orgao.esfera ? ESFERAS[c.orgao.esfera] : null}</Campo>
                  <Campo rotulo="Unidade">{c.unidade.nome ? nomeLegivel(c.unidade.nome) : null}</Campo>
                  <Campo rotulo="Município">{c.unidade.municipio ? `${c.unidade.municipio}/${c.unidade.uf ?? ''}` : null}</Campo>
                </dl>
              </section>

              <section>
                <h3>Fornecedor</h3>
                <dl>
                  <Campo rotulo="Nome">{nomeLegivel(c.fornecedor.nome)}</Campo>
                  <Campo rotulo={c.fornecedor.tipo_pessoa === 'PF' ? 'CPF' : 'CNPJ'}>
                    {c.fornecedor.tipo_pessoa === 'PF' ? c.fornecedor.ni : cnpj(c.fornecedor.ni)}
                  </Campo>
                  <Campo rotulo="Tipo">
                    {c.fornecedor.tipo_pessoa === 'PF' ? 'Pessoa física' : c.fornecedor.tipo_pessoa === 'PJ' ? 'Pessoa jurídica' : c.fornecedor.tipo_pessoa}
                  </Campo>
                </dl>
                {onFornecedor && c.fornecedor.tipo_pessoa !== 'PF' && c.fornecedor.ni && /^\d{14}$/.test(c.fornecedor.ni) && (
                  <button className="link-botao" onClick={() => onFornecedor(c.fornecedor.ni as string)}>
                    Ver todos os contratos deste fornecedor
                  </button>
                )}
              </section>

              {c.licitacao && (
                <section>
                  <h3>Licitação de origem</h3>
                  <dl>
                    <Campo rotulo="ID no PNCP">{c.licitacao.id}</Campo>
                    <Campo rotulo="Modalidade">{c.licitacao.modalidade}</Campo>
                    <Campo rotulo="Publicação">{dataBR(c.licitacao.data_publicacao)}</Campo>
                    <Campo rotulo="Valor estimado">{c.licitacao.valor_estimado ? brlTotal(c.licitacao.valor_estimado) : null}</Campo>
                    <Campo rotulo="Valor homologado">{c.licitacao.valor_homologado ? brlTotal(c.licitacao.valor_homologado) : null}</Campo>
                    <Campo rotulo="Situação">{c.licitacao.situacao}</Campo>
                  </dl>
                  {!c.licitacao.carregada && (
                    <p className="gaveta-explica">Os detalhes desta licitação ainda não foram coletados; consulte pelo link no PNCP.</p>
                  )}
                </section>
              )}

              <p className="gaveta-rodape">
                Dados informados pelo órgão ao PNCP{c.atualizado_pncp ? `, atualizados em ${dataBR(c.atualizado_pncp)}` : ''}.
              </p>
            </>
          )}
        </div>
      </aside>
    </div>
  )
}
