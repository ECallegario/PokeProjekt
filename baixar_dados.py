import json
import time
from pathlib import Path

import requests

#Base da PokéAPI, pasta de dados e cache em disco
BASE = "https://pokeapi.co/api/v2"
PASTA = Path("dados")
CACHE = PASTA / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

#Tipos de Pokémon e URL do sprite
TIPOS = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
         "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"]
SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{}.png"
sessao = requests.Session()

#Função para buscar dados na API com cache em disco, para evitar múltiplas requisições e permitir continuar caso a internet caia
def get(caminho):
    arq = CACHE / (caminho.replace("/", "_").replace("?", "_").replace("=", "_") + ".json")
    if arq.exists():
        #Transformar o conteúdo do arquivo JSON em um objeto Python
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
    #O 'jason.dumps' faz o contrário do 'json.loads'
    arq.write_text(json.dumps(r.json()), encoding="utf-8")
    time.sleep(0.05)
    #Transforma a resposta da API em um objeto Python (dicionário ou lista)
    return r.json()

#Informa a geração por meio de um endereço e converte o último dígito em um número inteiro
def geracao(url):
    return int(url.rstrip("/").split("/")[-1])

#Baixa os dados de cada espécie, montando um dicionário com as informações relevantes
def baixar_especies():
    total = get("pokemon-species?limit=1")["count"]
    especies = []
    for i in range(1, total + 1):
        #p são os dados dos pokemons e sp, os da espécie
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
        #Para conferir o funcionamento, ele printa a cada 50 espécies baixadas
        if i % 50 == 0:
            print(f"  espécies: {i}/{total}")
    return especies

#Recebe um conjunto de nomes de golpes e monta um dicionário com as informações relevantes
def baixar_golpes(nomes):
    golpes = {}
    for n, nome in enumerate(sorted(nomes), 1):
        m = get(f"move/{nome}")
        golpes[nome] = {
            "nome": nome, "tipo": m["type"]["name"], "categoria": m["damage_class"]["name"],
            "poder": m["power"], "precisao": m["accuracy"], "pp": m["pp"], "prioridade": m["priority"],
            "geracao": geracao(m["generation"]["url"]),
        }
        #Para conferir o funcionamento, ele printa a cada 100 golpes baixados
        if n % 100 == 0:
            print(f"  golpes: {n}/{len(nomes)}")
    return golpes

#Consulta as relações de dano entre os tipos, montando um dicionário
def baixar_tipos():
    tabela = {}
    for t in TIPOS:
        rel = get(f"type/{t}")["damage_relations"]
        tabela[t] = {"dobro": [x["name"] for x in rel["double_damage_to"]],
                     "metade": [x["name"] for x in rel["half_damage_to"]],
                     "zero": [x["name"] for x in rel["no_damage_to"]]}
    return tabela

#Consulta as habilidades, montando um dicionário com nome e descrição
def baixar_habilidades(nomes):
    habilidades = {}
    for nome in sorted(nomes):
        efeitos = get(f"ability/{nome}")["effect_entries"]
        #Seleciona a descrição em inglês, caso exista, ou uma string vazia
        desc = next((e["short_effect"] for e in efeitos if e["language"]["name"] == "en"), "")
        habilidades[nome] = {"nome": nome, "descricao": desc}
    return habilidades

#Baixa os dados de espécies, golpes, tipos e habilidades, salvando em arquivos JSON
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

#É necessário que a pasta "dados" exista, caso contrário o código não funciona :(