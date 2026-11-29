import { type Conflito } from "../api";

/**
 * Conflitos de classe funcional.
 *
 * Um ligante com classes divergentes não conta para nenhuma delas até alguém
 * decidir. O tamanho desta fila é, por si, um resultado: mede quanto do dado
 * publicado não sustenta a distinção que o produto promete fazer.
 */
export function Conflitos({ itens }: { itens: Conflito[] }) {
  if (itens.length === 0) {
    return (
      <div className="cartao">
        <p style={{ margin: 0 }}>Nenhum conflito aberto.</p>
        <p className="sutil" style={{ marginBottom: 0 }}>
          Conflito é o mesmo ligante recebendo classes funcionais divergentes. Enquanto
          existir, o ligante fica fora da contagem — nem para uma classe, nem para a outra.
        </p>
      </div>
    );
  }

  return (
    <div className="cartao">
      <p className="sutil" style={{ marginTop: 0 }}>
        {itens.length} conflito(s) aberto(s). Nenhum destes ligantes conta para o gate.
      </p>
      <table>
        <thead>
          <tr>
            <th>Ligante (InChIKey do parente)</th>
            <th>Alvo</th>
            <th>Classes divergentes</th>
            <th>Entre artigos</th>
          </tr>
        </thead>
        <tbody>
          {itens.map((c) => (
            <tr key={c.conflict_id}>
              <td><code>{c.parent_inchikey}</code></td>
              <td>{c.uniprot_accession ?? "—"}</td>
              <td>
                {Object.entries(c.divergent_classes).map(([classe, artigos]) => (
                  <div key={classe}>
                    {classe} <span className="sutil">({artigos.join(", ")})</span>
                  </div>
                ))}
              </td>
              <td>{c.spans_articles ? "sim" : "não"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
