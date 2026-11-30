import { type Concordancia, type Progresso as Dados } from "../api";

/**
 * Painel de progresso da curadoria.
 *
 * Base vazia é declarada vazia, com o próximo passo. Exibir zeros em barras de
 * progresso daria a impressão de um trabalho começado que não começou (§8.5).
 */
export function Progresso({ dados, concordancia }: { dados: Dados; concordancia: Concordancia | null }) {
  if (dados.base_vazia) {
    return (
      <>
        <div className="aviso">
          <strong>Nada ingerido ainda.</strong> A base está vazia — não há progresso a
          mostrar, e nenhum número abaixo seria resultado.
        </div>
        <div className="cartao">
          <p className="sutil" style={{ margin: 0 }}>
            Próximo passo: rodar <code>make fase-a</code> para o inventário e, com o gate
            decidido, a ingestão. A fila de curadoria se popula a partir dos ensaios cujo
            sistema de expressão só existe no texto livre.
          </p>
        </div>
      </>
    );
  }

  const cobertura =
    dados.decisoes_registradas > 0
      ? dados.decisoes_com_dupla_anotacao / dados.decisoes_registradas
      : 0;

  return (
    <>
      <div className="cartao">
        <div className="rotulo" style={{ marginBottom: "0.6rem" }}>Ensaios</div>
        <div className="grade">
          <Celula n={dados.ensaios_total} rotulo="total" />
          <Celula n={dados.ensaios_elegiveis} rotulo="elegíveis para treino" />
          <Celula n={dados.ensaios_pendentes} rotulo="pendentes de curadoria" />
          <Celula n={dados.ensaios_inelegiveis} rotulo="inelegíveis" />
        </div>
        <p className="sutil" style={{ marginBottom: 0 }}>
          Elegibilidade é coluna gerada pelo banco a partir de espécie, sistema de
          expressão e tipo de ensaio. Nenhum caminho de código a concede.
        </p>
      </div>

      <div className="cartao">
        <div className="rotulo" style={{ marginBottom: "0.6rem" }}>Base curada</div>
        <div className="grade">
          <Celula n={dados.ligantes} rotulo="ligantes distintos" />
          <Celula n={dados.medidas} rotulo="medidas" />
          <Celula n={dados.normalizacoes} rotulo="Emax normalizados" />
        </div>
        <p className="sutil" style={{ marginBottom: 0 }}>
          Ligantes contados por InChIKey do parente: sal e tautômero colapsados,
          estereoquímica preservada.
        </p>
      </div>

      <div className="cartao">
        <div className="rotulo" style={{ marginBottom: "0.6rem" }}>Conflitos e decisões</div>
        <div className="grade">
          <Celula n={dados.conflitos_abertos} rotulo="conflitos abertos" />
          <Celula n={dados.conflitos_resolvidos} rotulo="resolvidos" />
          <Celula n={dados.decisoes_registradas} rotulo="decisões registradas" />
          <Celula n={dados.decisoes_com_dupla_anotacao} rotulo="dupla anotação" />
        </div>
      </div>

      {dados.decisoes_registradas > 0 && cobertura === 0 && (
        <div className="aviso">
          <strong>Nenhuma decisão tem dupla anotação.</strong> Curador único não consegue
          medir a reprodutibilidade do próprio juízo, e é isso que um revisor de data
          paper vai pedir. Uma amostra de 10 a 15% anotada independentemente por um
          segundo farmacólogo converte isso num kappa reportável.
        </div>
      )}

      {concordancia && <BlocoConcordancia dados={concordancia} />}
    </>
  );
}

/**
 * Concordância entre anotadores.
 *
 * Kappa indefinido é mostrado como indefinido, com o motivo. Exibir zero
 * mentiria para baixo quando a concordância observada é total; exibir um
 * mentiria para cima quando o acaso explica tudo.
 */
function BlocoConcordancia({ dados }: { dados: Concordancia }) {
  const motivos: Record<string, string> = {
    anotadores_sem_item_em_comum:
      "nenhum item foi anotado de forma independente por um segundo curador",
    menos_de_dois_itens_pareados: "só há um item pareado — não sustenta kappa",
    ambos_usaram_um_unico_rotulo:
      "ambos usaram um único rótulo: o acaso explica toda a concordância e o kappa é indefinido, mesmo com 100% observado",
  };

  return (
    <div className="cartao">
      <div className="rotulo" style={{ marginBottom: "0.6rem" }}>
        Concordância entre anotadores
      </div>
      <div className="grade">
        <Celula n={dados.itens_pareados} rotulo="itens pareados" />
        <Celula
          n={dados.decisoes_marcadas_como_independentes}
          rotulo="anotações independentes"
        />
        <div>
          <div className="numero">
            {dados.kappa === null ? "—" : dados.kappa.toFixed(2)}
          </div>
          <div className="rotulo">kappa de Cohen</div>
        </div>
      </div>

      {dados.kappa === null ? (
        <p className="sutil" style={{ marginBottom: 0 }}>
          <strong>Kappa indefinido:</strong>{" "}
          {motivos[dados.motivo_indefinido ?? ""] ?? dados.motivo_indefinido}. Concordância
          observada: {(dados.concordancia_observada * 100).toFixed(0)}%.
        </p>
      ) : (
        <p className="sutil" style={{ marginBottom: 0 }}>
          Leitura: <strong>{dados.leitura}</strong>. Observada{" "}
          {(dados.concordancia_observada * 100).toFixed(0)}%, esperada por acaso{" "}
          {((dados.concordancia_esperada ?? 0) * 100).toFixed(0)}%.
        </p>
      )}
    </div>
  );
}

function Celula({ n, rotulo }: { n: number; rotulo: string }) {
  return (
    <div>
      <div className="numero">{n.toLocaleString("pt-BR")}</div>
      <div className="rotulo">{rotulo}</div>
    </div>
  );
}
