import { useEffect, useState, type CSSProperties } from "react";

/**
 * Fase 0 — a única tela existente é a declaração de capacidades.
 *
 * Ela existe por decisão de produto: o usuário deve ver o que a plataforma não
 * faz com o mesmo destaque do que ela faz (§11.4). Nenhum dado científico é
 * exibido aqui, e nada é simulado — não há mock de resultado (§8.5).
 */

type Capabilities = {
  name: string;
  version: string;
  document_version: string;
  intended_use: string;
  phase: string;
  implemented: string[];
  not_implemented: string[];
  disclaimers: string[];
};

export function App() {
  const [data, setData] = useState<Capabilities | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/meta/capabilities")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);

  // Falhas são exibidas, nunca ocultadas (§11.4).
  if (error) return <main style={wrap}><h1>PHARMAGEN AI</h1><p>API indisponível: {error}</p></main>;
  if (!data) return <main style={wrap}><h1>PHARMAGEN AI</h1><p>Carregando…</p></main>;

  return (
    <main style={wrap}>
      <h1>{data.name}</h1>
      <p>
        Versão {data.version} · Documento Mestre v{data.document_version} · {data.phase}
      </p>
      <p>
        <strong>Finalidade declarada:</strong> {data.intended_use}
      </p>

      <h2>Implementado</h2>
      <ul>{data.implemented.map((item) => <li key={item}>{item}</li>)}</ul>

      <h2>Não implementado</h2>
      <ul>{data.not_implemented.map((item) => <li key={item}>{item}</li>)}</ul>

      <h2>Limites</h2>
      <ul>{data.disclaimers.map((item) => <li key={item}>{item}</li>)}</ul>
    </main>
  );
}

const wrap: CSSProperties = {
  maxWidth: "48rem",
  margin: "0 auto",
  padding: "2rem 1.25rem",
  fontFamily: "system-ui, sans-serif",
  lineHeight: 1.6,
};
