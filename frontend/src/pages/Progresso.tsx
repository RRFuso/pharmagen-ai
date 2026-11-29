import { type Progresso as Dados } from "../api";

/**
 * Painel de progresso da curadoria.
 *
 * Base vazia é declarada vazia, com o próximo passo. Exibir zeros em barras de
 * progresso daria a impressão de um trabalho começado que não começou (§8.5).
 */
export function Progresso({ dados }: { dados: Dados }) {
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
    </>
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
