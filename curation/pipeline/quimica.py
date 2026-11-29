"""Canonização química, desduplicação e esqueletos de Bemis–Murcko.

Fecha dois furos que o inventário tinha:

**Desduplicação (§9.3).** Contar `molecule_chembl_id` como ligante distinto
infla o número que decide o gate. O mesmo princípio ativo registrado como
cloridrato e como base livre recebe identificadores diferentes e seria contado
duas vezes. A regra do documento é desduplicar por InChIKey considerando sal e
tautômero.

A canonização aqui é: remover contraíons e solvatos, neutralizar carga,
canonizar tautômero, gerar InChIKey. **A estereoquímica é preservada** — ela é
campo obrigatório da §9.3, e R- e S-propranolol não são o mesmo composto do
ponto de vista farmacológico. Forma de sal não é informação farmacológica;
configuração absoluta é.

**Diversidade de esqueleto (§10.5).** Scaffold split agrupa por esqueleto de
Bemis–Murcko, não por molécula. Ligantes aminérgicos compartilham amplamente a
ariloxipropanolamina, então contagem de ligantes suficiente com diversidade de
esqueleto insuficiente é um limiar que *parece* atendido.

**Falha fechada.** Sem RDKit, ou com SMILES que não parseia, estas funções
devolvem `None`. O inventário trata ausência de canonização como motivo para
excluir o registro da contagem do gate, nunca como permissão para contar o
registro bruto: um ligante que não se consegue canonizar é um ligante que não se
consegue garantir que não é duplicata.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem.MolStandardize import rdMolStandardize
    from rdkit.Chem.Scaffolds import MurckoScaffold

    RDLogger.DisableLog("rdApp.*")
    RDKIT_DISPONIVEL = True
    _VERSAO_RDKIT: str | None = Chem.rdBase.rdkitVersion
except ImportError:  # pragma: no cover - ambiente sem RDKit
    RDKIT_DISPONIVEL = False
    _VERSAO_RDKIT = None


class RDKitAusente(RuntimeError):
    """Operação química pedida em ambiente sem RDKit."""


def versao_rdkit() -> str | None:
    return _VERSAO_RDKIT


@dataclass(frozen=True, slots=True)
class IdentidadeQuimica:
    """Identidade canônica de um ligante, para desduplicação e split."""

    inchikey: str
    scaffold_smiles: str
    smiles_parente: str

    @property
    def scaffold_vazio(self) -> bool:
        """Molécula acíclica: Bemis–Murcko devolve esqueleto vazio.

        Não é erro. É informação: compostos acíclicos não são agrupáveis por
        esqueleto e precisam de tratamento próprio no scaffold split.
        """
        return self.scaffold_smiles == ""


@lru_cache(maxsize=65536)
def identificar(smiles: str | None) -> IdentidadeQuimica | None:
    """Canoniza um SMILES. Devolve None quando não é possível — nunca um palpite."""
    if not RDKIT_DISPONIVEL or not smiles:
        return None

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None

    try:
        # Remove contraíons e solvatos, depois neutraliza carga.
        parente = rdMolStandardize.ChargeParent(mol)
        if parente is None or parente.GetNumAtoms() == 0:
            return None
        # Canoniza tautômero: ceto/enol e congêneres deixam de gerar duplicata.
        parente = rdMolStandardize.TautomerEnumerator().Canonicalize(parente)
        if parente is None:
            return None

        inchikey = Chem.MolToInchiKey(parente)
        if not inchikey:
            return None

        esqueleto = MurckoScaffold.GetScaffoldForMol(parente)
        scaffold_smiles = Chem.MolToSmiles(esqueleto) if esqueleto is not None else ""

        return IdentidadeQuimica(
            inchikey=inchikey,
            scaffold_smiles=scaffold_smiles,
            smiles_parente=Chem.MolToSmiles(parente),
        )
    except Exception:  # noqa: BLE001 - RDKit sinaliza falha de sanitização por exceção
        return None


@dataclass(frozen=True, slots=True)
class DiversidadeEsqueleto:
    """Diversidade de esqueleto de um conjunto de ligantes."""

    ligantes: int
    esqueletos_distintos: int
    maior_esqueleto_ligantes: int
    aciclicos: int

    @property
    def fracao_maior_esqueleto(self) -> float:
        """Fração da classe concentrada no esqueleto mais populoso.

        É o número que diz se um scaffold split é possível: com fração alta, uma
        dobra carrega a classe quase inteira e o split deixa de separar.
        """
        return self.maior_esqueleto_ligantes / self.ligantes if self.ligantes else 0.0

    def as_dict(self) -> dict[str, float | int]:
        return {
            "ligantes": self.ligantes,
            "esqueletos_distintos": self.esqueletos_distintos,
            "maior_esqueleto_ligantes": self.maior_esqueleto_ligantes,
            "fracao_maior_esqueleto": round(self.fracao_maior_esqueleto, 4),
            "aciclicos": self.aciclicos,
        }


def medir_diversidade(identidades: list[IdentidadeQuimica]) -> DiversidadeEsqueleto:
    """Mede diversidade de esqueleto. Acíclicos contam como esqueletos distintos.

    Um composto acíclico não compartilha esqueleto com ninguém, então tratá-los
    como um único grupo "vazio" subestimaria a diversidade. Cada acíclico é o
    seu próprio grupo, e o total é reportado à parte para que a decisão seja
    informada.
    """
    contagem: dict[str, int] = {}
    aciclicos = 0

    for indice, identidade in enumerate(identidades):
        if identidade.scaffold_vazio:
            aciclicos += 1
            chave = f"__aciclico_{indice}__"
        else:
            chave = identidade.scaffold_smiles
        contagem[chave] = contagem.get(chave, 0) + 1

    return DiversidadeEsqueleto(
        ligantes=len(identidades),
        esqueletos_distintos=len(contagem),
        maior_esqueleto_ligantes=max(contagem.values(), default=0),
        aciclicos=aciclicos,
    )
