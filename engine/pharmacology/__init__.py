"""Pharmacological Intelligence — T1 a T4, conformal, domínio (§3.1, §5).

Tarefas:

- T1 classe funcional — cabeça **ordinal**, não multiclasse: as classes são
  cortes num contínuo de eficácia intrínseca, e tratar agonismo inverso e
  agonismo total como rótulos permutáveis joga fora a estrutura do problema.
- T2 eficácia intrínseca — Emax relativo contínuo, perda de Huber.
- T3 potência — baseline e âncora de calibração; consome modelo aberto em vez
  de reinventar.
- T4 seletividade — ΔpKi e ΔEmax entre pares de alvos.

Incerteza: **predição conformal** como mecanismo primário, convertida em regra
de abstenção — conjunto de predição com mais de uma classe devolve
"inconclusivo" com as classes compatíveis listadas (§5.2). Taxa de abstenção é
métrica de produto, não defeito.

Domínio de aplicabilidade acompanha toda predição: similaridade de Tanimoto ao
vizinho mais próximo, distância no espaço de descritores, sinal binário de
fora-de-domínio e identidade da versão de modelo e do conjunto de treino (§5.3).

Limiares de classificação são fixados **antes** do treino e registrados (§5.1).
Nenhum treino ocorre antes do gate da Fase A e do protocolo pré-registrado da
Fase B.

Fase responsável: D.
"""

PHASE = "D"
