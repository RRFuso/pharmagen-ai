"""Motores científicos do PHARMAGEN AI (§6).

Cinco módulos no v1; três diferidos por dependência, não por irrelevância
(Structural Dynamics, Molecular Generation, ADMET & Safety).

Estado na Fase 0: **interface declarada, implementação ausente**. Cada
subpacote documenta o que fará, em que fase, e sob que regra científica. A
escolha de declarar sem implementar é deliberada — o Documento Mestre adverte
que um prompt que pede oito módulos recebe oito módulos rasos (§16).

Nenhuma função deste pacote retorna dado sintético como se fosse resultado real
(§8.5). Onde não há implementação, a chamada levanta NotImplementedError com a
fase responsável.
"""

PHASE_0_IMPLEMENTED: tuple[str, ...] = ()
