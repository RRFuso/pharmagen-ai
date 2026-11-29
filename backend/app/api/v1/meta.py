"""Endpoint de capacidades declaradas."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.schemas.meta import CapabilityStatus

router = APIRouter(prefix="/meta", tags=["meta"])

IMPLEMENTED = [
    "Estrutura de repositório e ambientes reproduzíveis",
    "API com contratos validados e health checks",
    "Modelo de dados completo da seção 9, com elegibilidade de treino e "
    "normalização de Emax garantidas pelo esquema",
    "Logging estruturado e chave de cache por hash de execução",
    "Regras farmacológicas invioláveis como código testável",
    "Inventário da Fase A, com gate que recusa rodar sem limiar registrado",
    "Desduplicação por InChIKey de parente, conflito de rótulo e diversidade de esqueleto",
    "Ingestão com rejeição por motivo e proveniência de licença por registro",
    "Curation Console: fila, conflitos e decisão com justificativa obrigatória",
]

NOT_IMPLEMENTED = [
    "Predição de classe funcional (T1) — Fase D",
    "Eficácia intrínseca (T2), potência (T3), seletividade (T4), ADMET (T5) — Fases D e E",
    "Docking em dois estados e índice de seletividade conformacional — Fase 2",
    "Camada de representação e serviço de inferência — Fases C e D",
    "Otimização de lead e pontuação multiparamétrica — Fase E",
    "Dinâmica molecular, geração de novo e ADMET próprio — fora do v1",
    "Famílias fora dos GPCRs aminérgicos de classe A — fora do v1",
]

DISCLAIMERS = [
    "Nenhuma saída desta plataforma afirma que uma molécula é segura, eficaz ou candidata a fármaco.",
    "Docking não é evidência de ligação nem de atividade.",
    "Classe farmacológica não é emitida sem evidência funcional que a sustente.",
    "Ferramenta de pesquisa e priorização de hipóteses. Não é ferramenta de decisão clínica "
    "nem dispositivo médico na finalidade aqui definida.",
    "Nenhum dado sintético ou mock é exibido como resultado real.",
]


@router.get("/capabilities", response_model=CapabilityStatus)
def capabilities() -> CapabilityStatus:
    settings = get_settings()
    return CapabilityStatus(
        name=settings.app_name,
        version=settings.app_version,
        document_version=settings.document_version,
        intended_use=settings.pharmagen_intended_use,
        phase="Fase 1 — dados e curadoria",
        implemented=IMPLEMENTED,
        not_implemented=NOT_IMPLEMENTED,
        disclaimers=DISCLAIMERS,
    )
