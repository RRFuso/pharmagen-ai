import { useCallback, useEffect, useState } from "react";
import "./estilos.css";
import {
  api,
  type Capacidades,
  type Concordancia,
  type Conflito,
  type ItemDaFila,
  type Progresso as Dados,
} from "./api";
import { Progresso } from "./pages/Progresso";
import { Fila } from "./pages/Fila";
import { Conflitos } from "./pages/Conflitos";

type Aba = "progresso" | "fila" | "conflitos" | "capacidades";

const ABAS: { chave: Aba; rotulo: string }[] = [
  { chave: "progresso", rotulo: "Progresso" },
  { chave: "fila", rotulo: "Fila de curadoria" },
  { chave: "conflitos", rotulo: "Conflitos" },
  { chave: "capacidades", rotulo: "O que a plataforma faz" },
];

export function App() {
  const [aba, setAba] = useState<Aba>("progresso");
  const [progresso, setProgresso] = useState<Dados | null>(null);
  const [fila, setFila] = useState<ItemDaFila[] | null>(null);
  const [conflitos, setConflitos] = useState<Conflito[] | null>(null);
  const [capacidades, setCapacidades] = useState<Capacidades | null>(null);
  const [concordancia, setConcordancia] = useState<Concordancia | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      const [p, f, c, cap, conc] = await Promise.all([
        api.progresso(),
        api.fila(),
        api.conflitos(),
        api.capacidades(),
        api.concordancia(),
      ]);
      setProgresso(p);
      setFila(f);
      setConflitos(c);
      setCapacidades(cap);
      setConcordancia(conc);
    } catch (e) {
      // Falha é exibida, nunca ocultada (§11.4). Sem dado parcial inventado.
      setErro((e as Error).message);
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <div className="casca">
      <header>
        <h1>PHARMAGEN AI · Curation Console</h1>
        <p>
          {capacidades
            ? `${capacidades.phase} · documento mestre v${capacidades.document_version} · finalidade: ${capacidades.intended_use}`
            : "carregando estado da plataforma…"}
        </p>
      </header>

      <nav>
        {ABAS.map(({ chave, rotulo }) => (
          <button
            key={chave}
            onClick={() => setAba(chave)}
            aria-current={aba === chave ? "page" : undefined}
          >
            {rotulo}
          </button>
        ))}
        <button onClick={() => void carregar()} style={{ marginLeft: "auto" }}>
          {carregando ? "atualizando…" : "atualizar"}
        </button>
      </nav>

      {erro && (
        <div className="falha">
          <strong>API indisponível:</strong> {erro}
          <div className="sutil" style={{ marginTop: "0.3rem" }}>
            Nenhum número é exibido nesta condição. Verifique se a API e o banco estão no ar
            (<code>docker compose up</code>) e se as migrações rodaram.
          </div>
        </div>
      )}

      {!erro && carregando && <div className="cartao">Carregando…</div>}

      {!erro && !carregando && (
        <main>
          {aba === "progresso" && progresso && (
            <Progresso dados={progresso} concordancia={concordancia} />
          )}
          {aba === "fila" && fila && <Fila itens={fila} aoDecidir={() => void carregar()} />}
          {aba === "conflitos" && conflitos && <Conflitos itens={conflitos} />}
          {aba === "capacidades" && capacidades && <Capacidade dados={capacidades} />}
        </main>
      )}

      <footer className="sutil" style={{ marginTop: "2rem" }}>
        Ferramenta de pesquisa e apoio à decisão científica. Nenhuma saída substitui
        validação experimental. Não é ferramenta de decisão clínica nem dispositivo médico
        na finalidade declarada.
      </footer>
    </div>
  );
}

function Capacidade({ dados }: { dados: Capacidades }) {
  return (
    <>
      <div className="cartao">
        <div className="rotulo">Implementado</div>
        <ul>{dados.implemented.map((i) => <li key={i}>{i}</li>)}</ul>
      </div>
      <div className="cartao">
        <div className="rotulo">Não implementado</div>
        <ul>{dados.not_implemented.map((i) => <li key={i}>{i}</li>)}</ul>
      </div>
      <div className="cartao">
        <div className="rotulo">Limites</div>
        <ul>{dados.disclaimers.map((i) => <li key={i}>{i}</li>)}</ul>
      </div>
    </>
  );
}
