"""Modelos ORM.

Fase 0 implementa identidade, execução, ambiente de software e proveniência de
licença. O restante do modelo de dados da §9 — alvos, sítios, química,
evidência experimental, referência de ensaio, curadoria e MLOps — entra na
Fase 1, quando houver dado para habitá-lo.
"""

from backend.app.models.execution import (
    DataProvenance,
    RunStatus,
    SoftwareEnvironment,
    WorkflowRun,
)
from backend.app.models.identity import Organization, Project, User

__all__ = [
    "DataProvenance",
    "Organization",
    "Project",
    "RunStatus",
    "SoftwareEnvironment",
    "User",
    "WorkflowRun",
]
