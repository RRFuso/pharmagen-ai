/**
 * Cliente da API. Nenhuma função aqui inventa valor de retorno: falha de rede
 * sobe como erro para a tela mostrar, porque dado ausente é exibido e nunca
 * ocultado (§11.4).
 */

const BASE = "/api/v1";

export type Progresso = {
  ensaios_total: number;
  ensaios_elegiveis: number;
  ensaios_pendentes: number;
  ensaios_inelegiveis: number;
  conflitos_abertos: number;
  conflitos_resolvidos: number;
  decisoes_registradas: number;
  decisoes_com_dupla_anotacao: number;
  ligantes: number;
  medidas: number;
  normalizacoes: number;
  base_vazia: boolean;
};

export type TipoPendencia = "sistema_de_expressao" | "atividade_basal" | "conflito_de_classe";

export type ItemDaFila = {
  assay_id: string;
  external_assay_id: string | null;
  tipo: TipoPendencia;
  description: string | null;
  species: string | null;
  assay_type: string | null;
  expression_system: string | null;
  expression_system_candidate: string | null;
  expression_system_source: string | null;
  basal_activity_measurable: boolean | null;
  basal_activity_candidate: boolean | null;
  reference_external_id: string | null;
  reference_year: number | null;
  medidas: number;
  eligible_for_training: boolean;
  campos_ausentes: string[];
};

export type Conflito = {
  conflict_id: string;
  parent_inchikey: string;
  uniprot_accession: string | null;
  divergent_classes: Record<string, string[]>;
  spans_articles: boolean;
  status: string;
};

export type Concordancia = {
  itens_pareados: number;
  concordancia_observada: number;
  concordancia_esperada: number | null;
  kappa: number | null;
  motivo_indefinido: string | null;
  leitura: string | null;
  matriz: Record<string, Record<string, number>>;
  decisoes_totais: number;
  decisoes_marcadas_como_independentes: number;
};

export type Regra = {
  code: string;
  version: number;
  description: string;
  document_section: string | null;
  active: boolean;
  automatizada: boolean;
};

export type Capacidades = {
  name: string;
  version: string;
  document_version: string;
  intended_use: string;
  phase: string;
  implemented: string[];
  not_implemented: string[];
  disclaimers: string[];
};

export type Decisao = {
  acao: "confirmar" | "rejeitar" | "inconclusivo";
  justificativa: string;
  valor_confirmado?: string | null;
  atividade_basal_confirmada?: boolean | null;
  dupla_anotacao?: boolean;
  regra?: string | null;
};

async function pedir<T>(rota: string, opcoes?: RequestInit): Promise<T> {
  const resposta = await fetch(`${BASE}${rota}`, {
    ...opcoes,
    headers: { "Content-Type": "application/json", ...(opcoes?.headers ?? {}) },
  });
  if (!resposta.ok) {
    let detalhe = `HTTP ${resposta.status}`;
    try {
      const corpo = await resposta.json();
      if (corpo?.detail) detalhe = String(corpo.detail);
    } catch {
      // resposta sem JSON: fica o código
    }
    throw new Error(detalhe);
  }
  return resposta.json() as Promise<T>;
}

export const api = {
  progresso: () => pedir<Progresso>("/curation/progress"),
  fila: () => pedir<ItemDaFila[]>("/curation/queue"),
  conflitos: () => pedir<Conflito[]>("/curation/conflicts"),
  capacidades: () => pedir<Capacidades>("/meta/capabilities"),
  concordancia: () => pedir<Concordancia>("/curation/agreement"),
  regras: () => pedir<Regra[]>("/curation/rules"),
  decidir: (assayId: string, decisao: Decisao) =>
    pedir<{ decision_id: string; eligible_for_training: boolean | null }>(
      `/curation/assays/${assayId}/decisions`,
      { method: "POST", body: JSON.stringify(decisao) },
    ),
};

export const MINIMO_JUSTIFICATIVA = 15;
