"""Modelos ORM.

Fase 0 implementou identidade, execução, ambiente de software e proveniência
de licença. Fase 1 acrescenta o restante do modelo de dados da §9: alvos,
estruturas, estados conformacionais, química, evidência experimental,
referência de ensaio e curadoria.

Duas regras do documento vivem no **esquema**, não em Python (ver
`evidence.py`): a elegibilidade de treino da §9.4, como coluna gerada, e a
normalização de Emax da §5.1, como estrutura mais CHECK.
"""

from backend.app.models.chemistry import Ligand, MolecularProperty
from backend.app.models.curation import (
    ConflictStatus,
    CurationConflict,
    CurationDecision,
    CurationOutcome,
    CurationRule,
)
from backend.app.models.evidence import (
    ExperimentalAssay,
    ExperimentalResult,
    MeasurementKind,
    NormalizationRecord,
    Reference,
    ReferenceAgonist,
)
from backend.app.models.execution import (
    DataProvenance,
    RunStatus,
    SoftwareEnvironment,
    WorkflowRun,
)
from backend.app.models.identity import Organization, Project, User
from backend.app.models.targets import ConformationalState, ProteinStructure, ProteinTarget

__all__ = [
    "ConflictStatus",
    "ConformationalState",
    "CurationConflict",
    "CurationDecision",
    "CurationOutcome",
    "CurationRule",
    "DataProvenance",
    "ExperimentalAssay",
    "ExperimentalResult",
    "Ligand",
    "MeasurementKind",
    "MolecularProperty",
    "NormalizationRecord",
    "Organization",
    "Project",
    "Reference",
    "ReferenceAgonist",
    "ProteinStructure",
    "ProteinTarget",
    "RunStatus",
    "SoftwareEnvironment",
    "User",
    "WorkflowRun",
]
