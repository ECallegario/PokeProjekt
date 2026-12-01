"""Baixa tudo da PokéAPI uma única vez e gera dados/*.json. Rode: python baixar_dados.py"""
import json
import time
from pathlib import Path

import requests

BASE = "https://pokeapi.co/api/v2"
PASTA = Path("dados")
CACHE = PASTA / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

TIPOS = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
         "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"]
SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{}.png"
sessao = requests.Session()


def get(caminho):
    """Busca na API com cache em disco (se cair a internet, rode de novo e ele continua)."""
    arq = CACHE / (caminho.replace("/", "_").replace("?", "_").replace("=", "_") + ".json")
    if arq.exists():
        return json.loads(arq.read_text(encoding="utf-8"))
    for tentativa in range(3):
        try:
            r = sessao.get(f"{BASE}/{caminho}", timeout=15)
            r.raise_for_status()
            break
        except requests.RequestException:
            if tentativa == 2:
                raise
            time.sleep(2)
    arq.write_text(json.dumps(r.json()), encoding="utf-8")
    time.sleep(0.05)   # gentileza com a API
    return r.json()


def geracao(url):
    return int(url.rstrip("/").split("/")[-1])   # .../generation/7/ -> 7


def baixar_especies():
    total = get("pokemon-species?limit=1")["count"]
    especies = []
    for i in range(1, total + 1):
        p, sp = get(f"pokemon/{i}"), get(f"pokemon-species/{i}")
        especies.append({
            "id": i, "nome": p["name"],
            "tipos": [t["type"]["name"] for t in sorted(p["types"], key=lambda t: t["slot"])],
            "status": {s["stat"]["name"]: s["base_stat"] for s in p["stats"]},
            "habilidades": [{"nome": a["ability"]["name"], "oculta": a["is_hidden"]} for a in p["abilities"]],
            "golpes": sorted(m["move"]["name"] for m in p["moves"]),
            "altura": p["height"] / 10, "peso": p["weight"] / 10,
            "geracao": geracao(sp["generation"]["url"]),
            "lendario": sp["is_legendary"], "mitico": sp["is_mythical"], "sprite": SPRITE.format(i),
        })
        if i % 50 == 0:
            print(f"  espécies: {i}/{total}")
    return especies


def baixar_golpes(nomes):
    golpes = {}
    for n, nome in enumerate(sorted(nomes), 1):
        m = get(f"move/{nome}")
        golpes[nome] = {
            "nome": nome, "tipo": m["type"]["name"], "categoria": m["damage_class"]["name"],
            "poder": m["power"], "precisao": m["accuracy"], "pp": m["pp"], "prioridade": m["priority"],
            "geracao": geracao(m["generation"]["url"]),
        }
        if n % 100 == 0:
            print(f"  golpes: {n}/{len(nomes)}")
    return golpes


def baixar_tipos():
    tabela = {}
    for t in TIPOS:
        rel = get(f"type/{t}")["damage_relations"]
        tabela[t] = {"dobro": [x["name"] for x in rel["double_damage_to"]],
                     "metade": [x["name"] for x in rel["half_damage_to"]],
                     "zero": [x["name"] for x in rel["no_damage_to"]]}
    return tabela


def baixar_habilidades(nomes):
    habilidades = {}
    for nome in sorted(nomes):
        efeitos = get(f"ability/{nome}")["effect_entries"]
        desc = next((e["short_effect"] for e in efeitos if e["language"]["name"] == "en"), "")
        habilidades[nome] = {"nome": nome, "descricao": desc}
    return habilidades


if __name__ == "__main__":
    print("Baixando espécies...")
    especies = baixar_especies()
    print("Baixando golpes...")
    golpes = baixar_golpes({g for e in especies for g in e["golpes"]})
    print("Baixando tipos e habilidades...")
    tipos = baixar_tipos()
    habilidades = baixar_habilidades({h["nome"] for e in especies for h in e["habilidades"]})
    for arquivo, dados in [("especies", especies), ("golpes", golpes), ("tipos", tipos), ("habilidades", habilidades)]:
        (PASTA / f"{arquivo}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Pronto! Arquivos salvos em dados/")
