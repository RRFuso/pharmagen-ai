import { useState } from "react";
import { api, MINIMO_JUSTIFICATIVA, type Decisao, type ItemDaFila } from "../api";

const TITULO: Record<string, string> = {
  sistema_de_expressao: "Sistema de expressão",
  atividade_basal: "Atividade basal",
  conflito_de_classe: "Conflito de classe",
};

/**
 * Fila de curadoria.
 *
 * O candidato detectado por heurística aparece marcado como heurística, nunca
 * como se fosse campo da fonte. Confirmar exige digitar o valor que passa a ser
 * oficial — aceitação por um clique gravaria a suposição da regex como dado
 * curado, e a coluna gerada passaria a conceder elegibilidade de treino com
 * base nela.
 */
export function Fila({ itens, aoDecidir }: { itens: ItemDaFila[]; aoDecidir: () => void }) {
  if (itens.length === 0) {
    return (
      <div className="cartao">
        <p style={{ margin: 0 }}>Nenhum registro aguardando julgamento.</p>
        <p className="sutil" style={{ marginBottom: 0 }}>
          Registros sem nenhum sinal do campo ausente não entram na fila: são inelegíveis,
          não pendentes. Não há o que decidir sobre eles.
        </p>
      </div>
    );
  }

  return (
    <>
      <p className="sutil">
        {itens.length} registro(s) na fila. Ordenados por tipo e por número de medidas que
        a decisão destrava.
      </p>
      {itens.map((item) => (
        <Cartao key={item.assay_id} item={item} aoDecidir={aoDecidir} />
      ))}
    </>
  );
}

function Cartao({ item, aoDecidir }: { item: ItemDaFila; aoDecidir: () => void }) {
  const [valor, setValor] = useState(item.expression_system_candidate ?? "");
  const [basal, setBasal] = useState<"" | "sim" | "nao">("");
  const [justificativa, setJustificativa] = useState("");
  const [dupla, setDupla] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const curta = justificativa.trim().length < MINIMO_JUSTIFICATIVA;
  const ehSistema = item.tipo === "sistema_de_expressao";
  const faltaValor = ehSistema ? valor.trim() === "" : basal === "";

  async function enviar(acao: Decisao["acao"]) {
    setErro(null);
    setEnviando(true);
    try {
      await api.decidir(item.assay_id, {
        acao,
        justificativa: justificativa.trim(),
        valor_confirmado: ehSistema ? valor.trim() : null,
        atividade_basal_confirmada: ehSistema ? null : basal === "sim",
        dupla_anotacao: dupla,
      });
      aoDecidir();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="cartao">
      <div style={{ display: "flex", justifyContent: "space-between", gap: "1rem" }}>
        <div>
          <strong>{TITULO[item.tipo] ?? item.tipo}</strong>{" "}
          <span className="marca">{item.medidas} medida(s)</span>
        </div>
        <code>{item.external_assay_id ?? item.assay_id.slice(0, 8)}</code>
      </div>

      <table style={{ marginTop: "0.7rem" }}>
        <tbody>
          <tr>
            <th style={{ width: "11rem" }}>Descrição da fonte</th>
            <td>{item.description ?? <span className="sutil">(sem descrição)</span>}</td>
          </tr>
          <tr>
            <th>Artigo</th>
            <td>
              {item.reference_external_id ?? "—"}
              {item.reference_year ? ` · ${item.reference_year}` : ""}
            </td>
          </tr>
          <tr>
            <th>Espécie</th>
            <td>{item.species ?? <span className="sutil">(ausente)</span>}</td>
          </tr>
          <tr>
            <th>Tipo de ensaio</th>
            <td>{item.assay_type ?? <span className="sutil">(ausente)</span>}</td>
          </tr>
          {ehSistema && (
            <tr>
              <th>Sistema sugerido</th>
              <td>
                {item.expression_system_candidate ?? "—"}{" "}
                <span
                  className={
                    item.expression_system_source === "structured"
                      ? "marca estruturada"
                      : "marca heuristica"
                  }
                >
                  {item.expression_system_source === "structured"
                    ? "campo da fonte"
                    : "heurística sobre texto livre"}
                </span>
              </td>
            </tr>
          )}
          <tr>
            <th>Falta para treinar</th>
            <td>{item.campos_ausentes.join(", ") || "—"}</td>
          </tr>
        </tbody>
      </table>

      {ehSistema ? (
        <>
          <label htmlFor={`v-${item.assay_id}`}>
            Sistema de expressão oficial (corrija se a sugestão estiver errada)
          </label>
          <input
            id={`v-${item.assay_id}`}
            type="text"
            value={valor}
            onChange={(e) => setValor(e.target.value)}
          />
        </>
      ) : (
        <>
          <label htmlFor={`b-${item.assay_id}`}>
            O sistema tem atividade constitutiva mensurável?
          </label>
          <select
            id={`b-${item.assay_id}`}
            value={basal}
            onChange={(e) => setBasal(e.target.value as "" | "sim" | "nao")}
          >
            <option value="">selecione</option>
            <option value="sim">sim, medida e presente</option>
            <option value="nao">não, medida e ausente</option>
          </select>
          <p className="sutil" style={{ marginBottom: 0 }}>
            Deixar sem resposta mantém o subtipo de antagonismo indeterminado. "Não se
            sabe" e "medido e ausente" não são a mesma coisa.
          </p>
        </>
      )}

      <label htmlFor={`j-${item.assay_id}`}>Justificativa (obrigatória)</label>
      <textarea
        id={`j-${item.assay_id}`}
        value={justificativa}
        onChange={(e) => setJustificativa(e.target.value)}
        placeholder="Onde no artigo está a informação que sustenta esta decisão."
      />
      <div className={curta ? "contador curto" : "contador"}>
        {justificativa.trim().length}/{MINIMO_JUSTIFICATIVA} caracteres mínimos — a
        justificativa é o que permite refazer a curadoria quando uma regra muda.
      </div>

      <label style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
        <input type="checkbox" checked={dupla} onChange={(e) => setDupla(e.target.checked)} />
        Anotação independente (entra na amostra de concordância)
      </label>

      {erro && <div className="falha" style={{ marginTop: "0.7rem" }}>{erro}</div>}

      <div className="linha-acoes">
        <button
          className="acao"
          disabled={enviando || curta || faltaValor}
          onClick={() => enviar("confirmar")}
        >
          Confirmar
        </button>
        <button
          className="acao secundaria"
          disabled={enviando || curta}
          onClick={() => enviar("rejeitar")}
        >
          Rejeitar
        </button>
        <button
          className="acao secundaria"
          disabled={enviando || curta}
          onClick={() => enviar("inconclusivo")}
        >
          Inconclusivo
        </button>
      </div>
    </div>
  );
}
