"""Núcleo do projeto (sem Streamlit): dados, modelos, efeitos, times e batalha."""
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import pandas as pd

PASTA = Path(__file__).parent / "dados"

# ======================= CONSTANTES =======================
ORDEM_STATUS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]
ROTULOS_STATUS = {
    "hp": "HP", "attack": "Ataque", "defense": "Defesa",
    "special-attack": "Atq. Esp.", "special-defense": "Def. Esp.", "speed": "Velocidade",
}

# tipo: (nome em português, cor)
_TIPOS = {
    "normal": ("Normal", "#A8A77A"), "fire": ("Fogo", "#EE8130"), "water": ("Água", "#6390F0"),
    "electric": ("Elétrico", "#F7D02C"), "grass": ("Planta", "#7AC74C"), "ice": ("Gelo", "#96D9D6"),
    "fighting": ("Lutador", "#C22E28"), "poison": ("Veneno", "#A33EA1"), "ground": ("Terra", "#E2BF65"),
    "flying": ("Voador", "#A98FF3"), "psychic": ("Psíquico", "#F95587"), "bug": ("Inseto", "#A6B91A"),
    "rock": ("Pedra", "#B6A136"), "ghost": ("Fantasma", "#735797"), "dragon": ("Dragão", "#6F35FC"),
    "dark": ("Sombrio", "#705746"), "steel": ("Aço", "#B7B7CE"), "fairy": ("Fada", "#D685AD"),
}
TIPOS_PT = {k: v[0] for k, v in _TIPOS.items()}
CORES_TIPOS = {k: v[1] for k, v in _TIPOS.items()}

# natureza: (status que sobe 10%, status que cai 10%); neutras = (None, None)
_ABREV = {"atk": "attack", "def": "defense", "spa": "special-attack",
          "spd": "special-defense", "spe": "speed"}
_NAT = ("lonely atk def, brave atk spe, adamant atk spa, naughty atk spd, bold def atk, "
        "relaxed def spe, impish def spa, lax def spd, timid spe atk, hasty spe def, "
        "jolly spe spa, naive spe spd, modest spa atk, mild spa def, quiet spa spe, "
        "rash spa spd, calm spd atk, gentle spd def, sassy spd spe, careful spd spa")
NATUREZAS = {n: (None, None) for n in ("hardy", "docile", "serious", "bashful", "quirky")}
for _item in _NAT.split(", "):
    _n, _sobe, _desce = _item.split()
    NATUREZAS[_n] = (_ABREV[_sobe], _ABREV[_desce])

# habilidade -> tipo de ataque ao qual ela dá imunidade
IMUNIDADES_HABILIDADE = {
    "levitate": "ground", "flash-fire": "fire", "water-absorb": "water", "dry-skin": "water",
    "storm-drain": "water", "volt-absorb": "electric", "lightning-rod": "electric",
    "motor-drive": "electric", "sap-sipper": "grass",
}


def bonito(texto):
    return texto.replace("-", " ").title()


def _ler(nome):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


# ======================= DADOS =======================
@dataclass
class Especie:
    id: int
    nome: str
    tipos: list
    status: dict          # hp, attack, defense, special-attack, special-defense, speed
    habilidades: list     # [{"nome": ..., "oculta": bool}, ...]
    golpes: list          # nomes dos golpes que aprende
    altura: float
    peso: float
    geracao: int
    lendario: bool
    mitico: bool
    sprite: str

    @property
    def total_status(self):
        return sum(self.status.values())

    @property
    def nome_exibicao(self):
        return bonito(self.nome)


@dataclass
class Golpe:
    nome: str
    tipo: str
    categoria: str              # physical / special / status
    poder: Optional[int]
    precisao: Optional[int]     # None = nunca erra
    pp: Optional[int]
    prioridade: int
    geracao: int

    @property
    def causa_dano(self):
        return self.categoria != "status" and self.poder is not None

    @property
    def nome_exibicao(self):
        return bonito(self.nome)


# usado quando acabam todos os PP
LUTA = Golpe("struggle", "normal", "physical", 50, None, 1, 0, 1)


class TabelaDeTipos:
    def __init__(self, brutos):
        self.tipos = list(brutos)
        self._m = {
            (a, d): 0.0 if d in r["zero"] else 2.0 if d in r["dobro"] else 0.5 if d in r["metade"] else 1.0
            for a, r in brutos.items() for d in self.tipos
        }

    def multiplicador(self, atacante, defensores):
        """Multiplicador total contra um defensor com 1 ou 2 tipos."""
        total = 1.0
        for d in defensores:
            total *= self._m.get((atacante, d), 1.0)   # tipos fora dos 18: neutro
        return total


class Repositorio:
    def __init__(self):
        self.especies = {e["id"]: Especie(**e) for e in _ler("especies.json")}
        self._por_nome = {e.nome: e for e in self.especies.values()}
        self.golpes = {n: Golpe(**g) for n, g in _ler("golpes.json").items()}
        self.habilidades = _ler("habilidades.json")
        self.tabela_tipos = TabelaDeTipos(_ler("tipos.json"))

    def especie(self, chave):
        return self.especies[chave] if isinstance(chave, int) else self._por_nome[chave.lower()]

    def golpe(self, nome):
        return self.golpes[nome]

    def golpes_da_especie(self, especie, so_dano=False):
        lista = [self.golpes[n] for n in especie.golpes if n in self.golpes]
        return [g for g in lista if g.causa_dano] if so_dano else lista

    def dataframe(self):
        """Uma linha por espécie, usada na Pokédex e nos gráficos."""
        return pd.DataFrame([{
            "id": e.id, "nome": e.nome_exibicao, "tipo1": e.tipos[0],
            "tipo2": e.tipos[1] if len(e.tipos) > 1 else None, "geracao": e.geracao,
            "lendario": e.lendario or e.mitico,
            **{ROTULOS_STATUS[k]: e.status[k] for k in ORDEM_STATUS},
            "Total": e.total_status, "altura": e.altura, "peso": e.peso, "sprite": e.sprite,
        } for e in self.especies.values()])


# ======================= POKÉMON =======================
@dataclass
class Pokemon:
    especie: Especie
    nivel: int = 50
    natureza: str = "hardy"
    habilidade: Optional[str] = None
    item: Optional[str] = None
    golpes: List[Golpe] = field(default_factory=list)
    iv: int = 31
    ev: int = 0

    def __post_init__(self):
        if not 1 <= self.nivel <= 100:
            raise ValueError("O nível deve estar entre 1 e 100.")
        if self.natureza not in NATUREZAS:
            raise ValueError(f"Natureza inválida: {self.natureza}")
        if len(self.golpes) > 4:
            raise ValueError("Um Pokémon só pode ter 4 golpes.")
        if self.habilidade is None:
            normais = [h["nome"] for h in self.especie.habilidades if not h["oculta"]]
            self.habilidade = (normais or [self.especie.habilidades[0]["nome"]])[0]
        self.status = self.calcular_status()
        self.restaurar()

    def calcular_status(self):
        """Fórmula oficial (gerações 3+), com IV e EV configuráveis."""
        sobe, desce = NATUREZAS[self.natureza]
        resultado = {}
        for chave in ORDEM_STATUS:
            base = self.especie.status[chave]
            parte = (2 * base + self.iv + self.ev // 4) * self.nivel // 100
            if chave == "hp":
                resultado[chave] = 1 if base == 1 else parte + self.nivel + 10   # Shedinja
            else:
                valor = parte + 5
                if chave == sobe:
                    valor = valor * 110 // 100
                elif chave == desce:
                    valor = valor * 90 // 100
                resultado[chave] = valor
        return resultado

    def restaurar(self):
        """Deixa o Pokémon pronto para uma nova batalha."""
        self.hp_atual = self.hp_max
        self.pp = {g.nome: (g.pp or 5) for g in self.golpes}
        self.estagios = {k: 0 for k in ORDEM_STATUS}   # alterações temporárias (-6 a +6)
        self.item_consumido = False

    @property
    def nome(self):
        return self.especie.nome_exibicao

    @property
    def tipos(self):
        return self.especie.tipos

    @property
    def hp_max(self):
        return self.status["hp"]

    @property
    def hp_percentual(self):
        return self.hp_atual / self.hp_max

    @property
    def derrotado(self):
        return self.hp_atual <= 0

    def receber_dano(self, dano):
        """Reduz o HP e devolve o dano realmente sofrido (nunca abaixo de 0)."""
        real = min(max(0, int(dano)), self.hp_atual)
        self.hp_atual -= real
        return real

    def curar(self, quantidade):
        real = min(max(0, int(quantidade)), self.hp_max - self.hp_atual)
        self.hp_atual += real
        return real


# ======================= EFEITOS (habilidades e itens) =======================
class EfeitoBase:
    """Ganchos neutros: cada habilidade ou item sobrescreve só o que precisa."""
    nome = "—"

    def ao_entrar(self, dono, oponente): return []
    def modificar_stat(self, dono, chave, valor): return valor
    def modificar_poder(self, atacante, golpe, poder): return poder
    def modificar_dano_final(self, atacante, golpe, dano): return dano
    def imune_a(self, tipo): return False
    def evitar_nocaute(self, dono): return None       # devolve mensagem se evitar o nocaute
    def apos_causar_dano(self, atacante, dano): return []
    def apos_receber_dano(self, dono): return []
    def fim_do_turno(self, dono): return []


class Habilidade(EfeitoBase):
    pass


class Item(EfeitoBase):
    pass


class ImpulsoDeTipo(Habilidade):
    """Blaze, Torrent, Overgrow, Swarm: +50% de poder no tipo quando HP <= 1/3."""

    def __init__(self, nome, tipo):
        self.nome, self.tipo = nome, tipo

    def modificar_poder(self, atacante, golpe, poder):
        if golpe.tipo == self.tipo and atacante.hp_atual * 3 <= atacante.hp_max:
            return int(poder * 1.5)
        return poder


class ImunidadeDeTipo(Habilidade):
    """Levitate, Flash Fire, Volt Absorb etc.: imunidade a um tipo."""

    def __init__(self, nome, tipo):
        self.nome, self.tipo = nome, tipo

    def imune_a(self, tipo):
        return tipo == self.tipo


class Intimidate(Habilidade):
    nome = "intimidate"

    def ao_entrar(self, dono, oponente):
        if oponente.estagios["attack"] <= -6:
            return [f"O Ataque de {oponente.nome} não pode diminuir mais!"]
        oponente.estagios["attack"] -= 1
        return [f"{dono.nome} intimidou {oponente.nome}! O Ataque de {oponente.nome} diminuiu."]


class Sturdy(Habilidade):
    nome = "sturdy"

    def evitar_nocaute(self, dono):
        if dono.hp_atual == dono.hp_max:
            return f"{dono.nome} resistiu ao golpe graças a Sturdy!"


class Leftovers(Item):
    nome = "leftovers"

    def fim_do_turno(self, dono):
        if dono.hp_atual < dono.hp_max:
            return [f"{dono.nome} recuperou {dono.curar(max(1, dono.hp_max // 16))} HP com Leftovers."]
        return []


class ChoiceBand(Item):
    nome = "choice-band"

    def modificar_stat(self, dono, chave, valor):
        return valor * 1.5 if chave == "attack" else valor


class LifeOrb(Item):
    nome = "life-orb"

    def modificar_dano_final(self, atacante, golpe, dano):
        return dano * 1.3

    def apos_causar_dano(self, atacante, dano):
        if dano > 0:
            perda = atacante.receber_dano(max(1, atacante.hp_max // 10))
            return [f"{atacante.nome} perdeu {perda} HP por causa da Life Orb."]
        return []


class OranBerry(Item):
    nome = "oran-berry"

    def apos_receber_dano(self, dono):
        if not dono.derrotado and dono.hp_atual * 2 <= dono.hp_max:
            dono.item_consumido = True
            return [f"{dono.nome} comeu a Oran Berry e recuperou {dono.curar(10)} HP."]
        return []


class FocusSash(Item):
    nome = "focus-sash"

    def evitar_nocaute(self, dono):
        if dono.hp_atual == dono.hp_max:
            dono.item_consumido = True
            return f"{dono.nome} se segurou com a Focus Sash!"


# Para adicionar um efeito novo: crie a subclasse e registre aqui.
HABILIDADES = {n: ImpulsoDeTipo(n, t) for n, t in
               [("blaze", "fire"), ("torrent", "water"), ("overgrow", "grass"), ("swarm", "bug")]}
HABILIDADES.update({n: ImunidadeDeTipo(n, t) for n, t in IMUNIDADES_HABILIDADE.items()})
HABILIDADES.update({"intimidate": Intimidate(), "sturdy": Sturdy()})
ITENS = {i.nome: i for i in (Leftovers(), ChoiceBand(), LifeOrb(), OranBerry(), FocusSash())}
_NEUTRO = EfeitoBase()


def efeitos_de(pokemon):
    """Habilidade e item (se ainda não consumido) de um Pokémon."""
    lista = [HABILIDADES.get(pokemon.habilidade, _NEUTRO)]
    if pokemon.item and not pokemon.item_consumido:
        lista.append(ITENS.get(pokemon.item, _NEUTRO))
    return lista


# ======================= CÁLCULO DE DANO =======================
def multiplicador_estagio(estagio):
    estagio = max(-6, min(6, estagio))
    return (2 + estagio) / 2 if estagio >= 0 else 2 / (2 - estagio)


@dataclass
class ResultadoDano:
    dano: int
    efetividade: float
    critico: bool
    imune: bool


class CalculadoraDeDano:
    def __init__(self, tabela, rng=None):
        self.tabela = tabela
        self.rng = rng or random.Random()

    def stat_efetivo(self, pokemon, chave):
        """Status em batalha: base x estágio x efeitos (ex.: Choice Band)."""
        valor = pokemon.status[chave] * multiplicador_estagio(pokemon.estagios[chave])
        for ef in efeitos_de(pokemon):
            valor = ef.modificar_stat(pokemon, chave, valor)
        return max(1, int(valor))

    def efetividade(self, defensor, tipo_golpe):
        if any(ef.imune_a(tipo_golpe) for ef in efeitos_de(defensor)):
            return 0.0
        return self.tabela.multiplicador(tipo_golpe, defensor.tipos)

    def calcular(self, atacante, defensor, golpe, critico=None, variacao=None):
        """Dano de um golpe. `critico` e `variacao` podem ser fixados (útil em testes)."""
        mult = self.efetividade(defensor, golpe.tipo)
        if mult == 0:
            return ResultadoDano(0, 0.0, False, True)

        fisico = golpe.categoria == "physical"
        ataque = self.stat_efetivo(atacante, "attack" if fisico else "special-attack")
        defesa = self.stat_efetivo(defensor, "defense" if fisico else "special-defense")
        poder = golpe.poder
        for ef in efeitos_de(atacante):
            poder = ef.modificar_poder(atacante, golpe, poder)

        base = ((2 * atacante.nivel // 5 + 2) * int(poder) * ataque // defesa) // 50 + 2
        if critico is None:
            critico = self.rng.random() < 1 / 24
        if variacao is None:
            variacao = self.rng.randint(85, 100) / 100
        stab = 1.5 if golpe.tipo in atacante.tipos else 1.0

        dano = base * (1.5 if critico else 1.0) * variacao * stab * mult
        for ef in efeitos_de(atacante):
            dano = ef.modificar_dano_final(atacante, golpe, dano)
        return ResultadoDano(max(1, int(dano)), mult, critico, False)


# ======================= TIME (análise) =======================
class Time:
    def __init__(self, tabela, membros):
        self.tabela = tabela
        self.membros: List[Pokemon] = list(membros)

    def matriz_fraquezas(self):
        """DataFrame: linhas = membros, colunas = 18 tipos de ataque (com imunidades de habilidade)."""
        def mult(m, t):
            return 0.0 if IMUNIDADES_HABILIDADE.get(m.habilidade) == t else self.tabela.multiplicador(t, m.tipos)
        return pd.DataFrame.from_dict(
            {f"{i + 1}. {m.nome}": [mult(m, t) for t in self.tabela.tipos] for i, m in enumerate(self.membros)},
            orient="index", columns=self.tabela.tipos)

    def resumo_fraquezas(self):
        m = self.matriz_fraquezas()
        return pd.DataFrame({"Fracos": (m > 1).sum(), "Resistentes": (m < 1).sum()}).T

    def alertas(self):
        """Textos de alerta, os mais graves primeiro."""
        m = self.matriz_fraquezas()
        criticos, avisos = [], []
        for t in m.columns:
            fracos, resist = int((m[t] > 1).sum()), int((m[t] < 1).sum())
            for i in range(len(m)):
                if m.iloc[i][t] >= 4:
                    criticos.append(f"Fraqueza dupla (4×) a {TIPOS_PT[t]}: {self.membros[i].nome}.")
            if fracos >= 2 and resist == 0:
                criticos.append(f"{fracos} Pokémon fracos a {TIPOS_PT[t]} e nenhum resiste.")
            elif fracos >= 3 and fracos > resist:
                avisos.append(f"{fracos} Pokémon fracos a {TIPOS_PT[t]} e só {resist} resistem.")
        return criticos + avisos

    def cobertura_ofensiva(self):
        """Para cada tipo defensor, o melhor multiplicador que o time causa (STAB + golpes de dano)."""
        ofensivos = set()
        for m in self.membros:
            ofensivos.update(m.tipos)
            ofensivos.update(g.tipo for g in m.golpes if g.causa_dano)
        return {d: max((self.tabela.multiplicador(a, [d]) for a in ofensivos), default=0.0)
                for d in self.tabela.tipos}

    def tipos_sem_cobertura(self):
        return [d for d, v in self.cobertura_ofensiva().items() if v < 2]

    def sugerir_membro(self, especies, top=5, total_minimo=450, incluir_lendarios=False):
        """[(pontuação, Especie)] das espécies que mais tapam os buracos do time."""
        if len(self.membros) >= 6:
            return []
        tipos = self.tabela.tipos
        m = self.matriz_fraquezas()
        # quanto mais o time sofre com um tipo, mais vale resistir a ele
        peso = {t: max(int((m[t] > 1).sum()) - int((m[t] < 1).sum()), 0) + 0.25 for t in tipos} if len(m) \
            else {t: 1.0 for t in tipos}
        sem_cob = set(self.tipos_sem_cobertura()) if self.membros else set()
        no_time = {x.especie.id for x in self.membros}

        resultados = []
        for e in especies:
            if e.id in no_time or e.total_status < total_minimo:
                continue
            if not incluir_lendarios and (e.lendario or e.mitico):
                continue
            score = 0.0
            for t in tipos:
                mult = self.tabela.multiplicador(t, e.tipos)
                score += peso[t] * (2.0 if mult == 0 else -math.log2(mult))   # resistir = +, fraqueza = -
            score += 0.5 * sum(any(self.tabela.multiplicador(a, [d]) >= 2 for a in e.tipos) for d in sem_cob)
            resultados.append((score + e.total_status / 600, e))   # desempate: mais fortes
        return sorted(resultados, key=lambda x: -x[0])[:top]


# ======================= BATALHA EM EQUIPES =======================
@dataclass
class Acao:
    tipo: str                        # "golpe" ou "trocar"
    golpe: Optional[Golpe] = None    # None com tipo "golpe" = Struggle (sem PP)
    indice: Optional[int] = None     # posição do Pokémon que entra (tipo "trocar")


class Lado:
    """Um jogador: nome, Pokémon do time e qual deles está em campo."""

    def __init__(self, nome, pokemons):
        if not 1 <= len(pokemons) <= 6:
            raise ValueError("Um time precisa ter de 1 a 6 Pokémon.")
        self.nome = nome
        self.pokemons = list(pokemons)
        self.indice_ativo = 0
        self.trocou_no_turno_anterior = False
        self.entrada_pendente = False

    @property
    def ativo(self):
        return self.pokemons[self.indice_ativo]

    @property
    def derrotado(self):
        return all(p.derrotado for p in self.pokemons)

    def reservas_vivas(self):
        return [i for i, p in enumerate(self.pokemons) if i != self.indice_ativo and not p.derrotado]


class BatalhaEquipes:
    def __init__(self, tabela, equipe1, equipe2, nome1="Jogador 1", nome2="Jogador 2", seed=None):
        self.lado1, self.lado2 = Lado(nome1, equipe1), Lado(nome2, equipe2)
        self.rng = random.Random(seed)
        self.calc = CalculadoraDeDano(tabela, self.rng)
        self.turno = 0
        self.log = []
        self._vencedor = None
        for lado in (self.lado1, self.lado2):
            for p in lado.pokemons:
                p.restaurar()
        self.log += [f"{nome1} escolheu {self.lado1.ativo.nome}!", f"{nome2} escolheu {self.lado2.ativo.nome}!"]
        self._entrar(self.lado1)
        self._entrar(self.lado2)

    # ---------- utilidades ----------
    def outro(self, lado):
        return self.lado2 if lado is self.lado1 else self.lado1

    def golpes_disponiveis(self, pokemon):
        return [g for g in pokemon.golpes if pokemon.pp[g.nome] > 0]

    @property
    def terminou(self):
        return self._vencedor is not None

    @property
    def vencedor(self):
        """O Lado vencedor (None enquanto a batalha não terminou)."""
        return self._vencedor

    @property
    def pendentes(self):
        """Lados que precisam escolher um substituto (Pokémon ativo derrotado)."""
        return [] if self.terminou else [l for l in (self.lado1, self.lado2) if l.ativo.derrotado]

    # ---------- entrada em campo ----------
    def _entrar(self, lado):
        dono, oponente = lado.ativo, self.outro(lado).ativo
        for ef in efeitos_de(dono):
            self.log += ef.ao_entrar(dono, oponente)

    def _anunciar_entrada(self, lado):
        """Dispara os efeitos de entrada. Se o adversário ainda não tem Pokémon em campo
        (os dois caíram no mesmo turno), espera ele entrar para os efeitos valerem para ambos."""
        outro = self.outro(lado)
        if outro.ativo.derrotado:
            lado.entrada_pendente = True
            return
        self._entrar(lado)
        if outro.entrada_pendente:
            outro.entrada_pendente = False
            self._entrar(outro)

    def _trocar(self, lado, indice):
        if not 0 <= indice < len(lado.pokemons) or indice == lado.indice_ativo or lado.pokemons[indice].derrotado:
            raise ValueError("Troca inválida.")
        saindo = lado.ativo
        if not saindo.derrotado:
            self.log.append(f"{lado.nome} recolheu {saindo.nome}!")
        saindo.estagios = {k: 0 for k in ORDEM_STATUS}
        lado.indice_ativo = indice
        self.log.append(f"{lado.nome} enviou {lado.ativo.nome}!")
        self._anunciar_entrada(lado)

    def substituir(self, lado, indice):
        """Substituição obrigatória após um nocaute. Devolve as linhas de log geradas."""
        if lado not in self.pendentes:
            raise RuntimeError("Esse lado não precisa de substituição agora.")
        inicio = len(self.log)
        self._trocar(lado, indice)
        return self.log[inicio:]

    # ---------- turno ----------
    def _validar(self, lado, acao):
        p = lado.ativo
        if acao.tipo == "trocar":
            i = acao.indice
            if i is None or not 0 <= i < len(lado.pokemons) or i == lado.indice_ativo or lado.pokemons[i].derrotado:
                raise ValueError("Troca inválida.")
            return acao
        if not self.golpes_disponiveis(p):
            return Acao("golpe", LUTA)
        g = acao.golpe
        if g is None or g.nome not in p.pp:
            raise ValueError(f"{p.nome} não possui esse golpe.")
        if p.pp[g.nome] <= 0:
            raise ValueError(f"Sem PP para {g.nome_exibicao}.")
        return acao

    def _velocidade(self, lado):
        return self.calc.stat_efetivo(lado.ativo, "speed")

    def executar_turno(self, acao1, acao2):
        """Executa um turno e devolve as linhas de log geradas nele."""
        if self.terminou:
            raise RuntimeError("A batalha já terminou.")
        if self.pendentes:
            raise RuntimeError("Há uma substituição pendente.")
        inicio = len(self.log)
        self.turno += 1
        self.log.append(f"--- Turno {self.turno} ---")

        acoes = [(self.lado1, self._validar(self.lado1, acao1)), (self.lado2, self._validar(self.lado2, acao2))]
        for lado, a in acoes:
            lado.trocou_no_turno_anterior = a.tipo == "trocar"

        # 1) trocas, da mais rápida para a mais lenta
        trocas = sorted((x for x in acoes if x[1].tipo == "trocar"),
                        key=lambda x: (self._velocidade(x[0]), self.rng.random()), reverse=True)
        for lado, a in trocas:
            self._trocar(lado, a.indice)

        # 2) golpes: prioridade > velocidade (de quem está em campo agora) > sorteio
        golpes = sorted((x for x in acoes if x[1].tipo == "golpe"),
                        key=lambda x: (x[1].golpe.prioridade, self._velocidade(x[0]), self.rng.random()),
                        reverse=True)
        for lado, a in golpes:
            if lado.ativo.derrotado:
                continue
            self._usar_golpe(lado, self.outro(lado), a.golpe)
            if self.terminou:
                break

        # 3) fim do turno (Leftovers etc.)
        if not self.terminou:
            for lado in (self.lado1, self.lado2):
                if not lado.ativo.derrotado:
                    for ef in efeitos_de(lado.ativo):
                        self.log += ef.fim_do_turno(lado.ativo)
            self.log += [f"{l.nome} precisa escolher o próximo Pokémon." for l in self.pendentes]
        return self.log[inicio:]

    def _usar_golpe(self, lado_atq, lado_def, golpe):
        atacante, defensor = lado_atq.ativo, lado_def.ativo
        if golpe is not LUTA:
            atacante.pp[golpe.nome] -= 1
        self.log.append(f"{atacante.nome} usou {golpe.nome_exibicao}!")

        if not golpe.causa_dano:
            self.log.append("Mas nada aconteceu (efeito de status não implementado).")
            return
        if golpe.precisao is not None and self.rng.random() * 100 >= golpe.precisao:
            self.log.append(f"O ataque de {atacante.nome} errou!")
            return

        res = self.calc.calcular(atacante, defensor, golpe)
        if res.imune:
            self.log.append(f"Não afeta {defensor.nome}...")
            return

        dano = res.dano
        if dano >= defensor.hp_atual:
            for ef in efeitos_de(defensor):
                msg = ef.evitar_nocaute(defensor)
                if msg:
                    dano = defensor.hp_atual - 1
                    self.log.append(msg)
                    break

        real = defensor.receber_dano(dano)
        if res.critico:
            self.log.append("Acerto crítico!")
        if res.efetividade > 1:
            self.log.append("É super efetivo!")
        elif res.efetividade < 1:
            self.log.append("Não é muito efetivo...")
        self.log.append(f"{defensor.nome} perdeu {real} HP ({defensor.hp_atual}/{defensor.hp_max}).")

        for ef in efeitos_de(atacante):
            self.log += ef.apos_causar_dano(atacante, real)
        if golpe is LUTA:
            self.log.append(f"{atacante.nome} perdeu {atacante.receber_dano(max(1, atacante.hp_max // 4))} HP pelo recuo.")

        if defensor.derrotado:
            self.log.append(f"{defensor.nome} foi derrotado!")
        else:
            for ef in efeitos_de(defensor):
                self.log += ef.apos_receber_dano(defensor)
        if atacante.derrotado:
            self.log.append(f"{atacante.nome} foi derrotado!")
        self._verificar_fim(lado_atq)

    def _verificar_fim(self, lado_atacante):
        d1, d2 = self.lado1.derrotado, self.lado2.derrotado
        if d1 and d2:
            self._vencedor = lado_atacante   # os dois caíram no mesmo golpe: quem atacou vence
            self.log.append(f"{lado_atacante.nome} derrubou o último Pokémon adversário antes de cair.")
        elif d1 or d2:
            self._vencedor = self.lado2 if d1 else self.lado1
        if self._vencedor is not None:
            self.log.append(f"{self._vencedor.nome} venceu a batalha!")

    # ---------- bot ----------
    def _dano_esperado(self, atq, dfd, golpe):
        """Dano médio (sem crítico, variação média) ponderado pela precisão."""
        if not golpe.causa_dano:
            return 0.0
        return self.calc.calcular(atq, dfd, golpe, critico=False, variacao=0.925).dano * (golpe.precisao or 100) / 100

    def _melhor_dano(self, atq, dfd):
        return max((self._dano_esperado(atq, dfd, g) for g in self.golpes_disponiveis(atq)), default=0.0)

    def _confronto(self, meu, dele):
        """> 1 significa que eu venço o duelo 1 contra 1."""
        return (self._melhor_dano(meu, dele) * meu.hp_atual) / max(
            self._melhor_dano(dele, meu) * max(dele.hp_atual, 1), 1e-6)

    def escolher_acao_bot(self, lado):
        atq, dfd = lado.ativo, self.outro(lado).ativo
        disponiveis = self.golpes_disponiveis(atq)
        if not disponiveis:
            return Acao("golpe", None)   # Struggle
        melhor = max(disponiveis, key=lambda g: self._dano_esperado(atq, dfd, g))

        reservas = lado.reservas_vivas()
        if reservas and not lado.trocou_no_turno_anterior:
            atual = self._confronto(atq, dfd)
            candidato = max(reservas, key=lambda i: self._confronto(lado.pokemons[i], dfd))
            valor = self._confronto(lado.pokemons[candidato], dfd)
            if atual < 0.7 and valor >= max(1.2, 2 * atual):
                return Acao("trocar", indice=candidato)
        return Acao("golpe", melhor)

    def escolher_substituto_bot(self, lado):
        dfd = self.outro(lado).ativo
        vivos = [i for i, p in enumerate(lado.pokemons) if not p.derrotado]
        return max(vivos, key=lambda i: self._confronto(lado.pokemons[i], dfd))


def equipe_aleatoria(repo, tamanho=3, nivel=50, rng=None):
    """Sorteia uma equipe: sem lendários, 4 golpes de dano entre os 12 mais fortes de cada espécie."""
    rng = rng or random.Random()
    especies = list(repo.especies.values())
    rng.shuffle(especies)
    equipe = []
    for e in especies:
        if e.total_status < 400 or e.lendario or e.mitico:
            continue
        golpes = repo.golpes_da_especie(e, so_dano=True)
        if len(golpes) < 4:
            continue
        golpes.sort(key=lambda g: g.poder * (1.5 if g.tipo in e.tipos else 1), reverse=True)
        equipe.append(Pokemon(
            e, nivel=nivel, natureza=rng.choice(list(NATUREZAS)),
            habilidade=rng.choice([h["nome"] for h in e.habilidades]),
            item=rng.choice([None, *ITENS]), golpes=rng.sample(golpes[:12], 4)))
        if len(equipe) == tamanho:
            break
    return equipe
