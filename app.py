import random

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from streamlit import config

from nucleo import (CORES_TIPOS, ITENS, NATUREZAS, ORDEM_STATUS, ROTULOS_STATUS, SEED_ESTATISTICA, TIPOS_PT,
                    Acao, BatalhaEquipes, Pokemon, Repositorio, Time, bonito, equipe_aleatoria, simular_probabilidade)

st.set_page_config(page_title="Poké Pojekt", layout="wide", page_icon=str("favicon-16x16.png"))

SS = st.session_state
ROT = [ROTULOS_STATUS[k] for k in ORDEM_STATUS]

#Mantém o estado dos campos quando a página deles não está sendo desenhada
for _k in list(SS):
    if isinstance(_k, str) and _k.startswith(("f_", "t1_", "t2_", "p1_", "p2_", "slot_", "hab_", "cmp_", "eq_",
                                              "rank_", "mont_", "est_", "prob_")):
        SS[_k] = SS[_k]


@st.cache_resource
#Carrega o repositório de dados
def carregar_repo():
    return Repositorio()


@st.cache_data
#Carrega o dataframe com os dados dos Pokémon
def carregar_df():
    return carregar_repo().dataframe()


repo, df = carregar_repo(), carregar_df()
IDS = df["id"].tolist()
NOMES = dict(zip(df["id"], df["nome"]))
TOTAL_MIN, TOTAL_MAX = int(df["Total"].min()), int(df["Total"].max())

#Valores iniciais dos campos (widgets com chave não recebem valor padrão)
for _chave, _valor in {"f_faixa": (TOTAL_MIN, TOTAL_MAX), "rank_status": "Total", "cmp_a": IDS[5], "cmp_b": IDS[8],
                       "mont_total": 450, "eq_aleat": True, "eq_tam1": 3, "eq_tam2": 3, "eq_fase": "montagem",
                       "est_sub": "Gráficos", "prob_tam1": 3, "prob_tam2": 3, "prob_n": 500,
                       "prob_cache": {}}.items():
    SS.setdefault(_chave, _valor)


#Temas do Streamlit e cores dos gráficos Plotly
TEMAS = {
    "Azul e verde": dict(
        base="light", paleta=["#8ea4d2", "#6279b8", "#49516f", "#496f5d", "#4c9f70"],
        bg="#ffffff", sec="#e9eef8", texto="#49516f", primaria="#4c9f70",
        lateral=("#49516f", "#6279b8", "#ffffff", "#8ea4d2"),
        grafico=["#6279b8", "#4c9f70", "#8ea4d2", "#496f5d", "#49516f"]),
    "Pêssego": dict(
        base="light", paleta=["#ffcdb2", "#ffb4a2", "#e5989b", "#b5838d", "#6d6875"],
        bg="#fff6f0", sec="#ffdcca", texto="#6d6875", primaria="#b5838d",
        lateral=("#6d6875", "#8a8493", "#fff6f0", "#ffcdb2"),
        grafico=["#b5838d", "#e5989b", "#6d6875", "#ffb4a2", "#ffcdb2"]),
    "Oceano": dict(
        base="light", paleta=["#ad7a99", "#b2cede", "#8cdfd6", "#6dc0d5", "#5a716a"],
        bg="#f4fafc", sec="#dcecf4", texto="#5a716a", primaria="#5a716a",
        lateral=("#5a716a", "#4a5d57", "#ffffff", "#8cdfd6"),
        grafico=["#6dc0d5", "#ad7a99", "#8cdfd6", "#5a716a", "#b2cede"]),
    "Noite": dict(
        base="dark", paleta=["#0d0630", "#18314f", "#384e77", "#8bbeb2", "#e6f9af"],
        bg="#0d0630", sec="#18314f", texto="#e6f9af", primaria="#8bbeb2",
        lateral=("#18314f", "#384e77", "#e6f9af", "#8bbeb2"),
        grafico=["#8bbeb2", "#e6f9af", "#6f8fc4", "#384e77"]),
    "Terra": dict(
        base="dark", paleta=["#171614", "#3a2618", "#754043", "#9a8873", "#37423d"],
        bg="#25221f", sec="#3a2618", texto="#e3d9c9", primaria="#9a8873",
        lateral=("#37423d", "#26302b", "#e3d9c9", "#9a8873"),
        grafico=["#9a8873", "#e3d9c9", "#754043", "#37423d"]),
}


@st.cache_resource
def _tema_aplicado():
    return {"nome": None}   #Vive enquanto o servidor do Streamlit estiver rodando


def aplicar_tema(nome):
    t = TEMAS[nome]
    r, g, b = (int(t["texto"][i:i + 2], 16) for i in (1, 3, 5))
    grade = f"rgba({r},{g},{b},0.18)"
    eixo = dict(gridcolor=grade, linecolor=grade, zerolinecolor=grade)
    nada = "rgba(0,0,0,0)"
    pio.templates["tema_atual"] = go.layout.Template(layout=dict(
        colorway=t["grafico"], font=dict(color=t["texto"]), paper_bgcolor=nada, plot_bgcolor=nada,
        xaxis=eixo, yaxis=eixo,
        polar=dict(bgcolor=nada, angularaxis=dict(gridcolor=grade, linecolor=grade),
                   radialaxis=dict(gridcolor=grade, linecolor=grade))))
    pio.templates.default = px.defaults.template = "tema_atual"

    estado = _tema_aplicado()
    if estado["nome"] != nome:
        fundo, sec, txt, destaque = t["lateral"]
        for chave, valor in {
            "theme.base": t["base"], "theme.primaryColor": t["primaria"], "theme.backgroundColor": t["bg"],
            "theme.secondaryBackgroundColor": t["sec"], "theme.textColor": t["texto"],
            "theme.linkColor": t["primaria"], "theme.sidebar.backgroundColor": fundo,
            "theme.sidebar.secondaryBackgroundColor": sec, "theme.sidebar.textColor": txt,
            "theme.sidebar.primaryColor": destaque,
        }.items():
            try:
                config.set_option(chave, valor)
            except RuntimeError:
                pass
        estado["nome"] = nome
        st.rerun()


def seletor_tema():
    with st.popover("Tema", icon=":material/palette:", width="stretch"):
        nome = st.selectbox("Paleta de cores", list(TEMAS), key="tema")
        st.markdown("".join(
            f"<span style='display:inline-block;width:30px;height:30px;margin-right:4px;"
            f"border-radius:6px;border:1px solid #8884;background:{c}'></span>"
            for c in TEMAS[nome]["paleta"]), unsafe_allow_html=True)
    return nome

#Funções pequenas reutilizadas em vários lugares
def fmt(i):
    return f"#{i:04d} {NOMES[i]}"

def badges(tipos):
    return "".join(
        f"<span style='background:{CORES_TIPOS.get(t, '#777')};color:white;padding:2px 12px;"
        f"border-radius:12px;margin-right:6px;font-size:0.9em'>{t.title()}</span>" for t in tipos)

def plotar(fig):
    st.plotly_chart(fig, theme=None, width="stretch")

def radar(especies):
    fig = go.Figure()
    for e in especies:
        vals = [e.status[k] for k in ORDEM_STATUS]
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=ROT + ROT[:1], fill="toself", name=e.nome_exibicao))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 255])), margin=dict(l=40, r=40, t=20, b=20),
                      showlegend=len(especies) > 1)
    return fig

#Desenha o painel de um Pokémon (imagem, nome, nível, tipos, HP, habilidade e item)
def painel(p, titulo):
    with st.container(border=True):
        st.caption(titulo)
        st.image(p.especie.sprite, width=140)
        st.markdown(f"### {p.nome} Nv.{p.nivel}")
        st.markdown(badges(p.tipos), unsafe_allow_html=True)
        pct = max(0.0, p.hp_percentual)
        cor = "#4caf50" if pct > 0.5 else "#fbc02d" if pct > 0.2 else "#e53935"
        st.markdown(f"<div style='background:#cfcfcf;border-radius:6px;height:14px;width:100%'>"
                    f"<div style='background:{cor};width:{pct * 100:.1f}%;height:14px;border-radius:6px'></div></div>",
                    unsafe_allow_html=True)
        st.write(f"**HP {p.hp_atual}/{p.hp_max}**" + ("  (derrotado)" if p.derrotado else ""))
        item = bonito(p.item) + (" (consumido)" if p.item_consumido else "") if p.item else "Nenhum"
        st.caption(f"Habilidade: {bonito(p.habilidade)} | Item: {item}")
        alterados = [f"{ROTULOS_STATUS[k]} {v:+d}" for k, v in p.estagios.items() if v != 0]
        if alterados:
            st.caption("Alterações: " + ", ".join(alterados))

#Devolve todos os controles ao estado inicial
def limpar_filtros():
    SS.update(f_busca="", f_tipos=[], f_ger=[], f_lend=False, f_faixa=(TOTAL_MIN, TOTAL_MAX))

#Desenha a barra lateral com os filtros e devolve o dataframe filtrado
def filtros():
    sb = st.sidebar
    sb.divider()
    sb.header("Filtros")
    sb.caption("Sem nada selecionado, todos os Pokémon aparecem. Cada filtro restringe o resultado.")
    busca = sb.text_input("Nome contém", key="f_busca")
    tipos = sb.multiselect("Tipo (tem todos os escolhidos)", sorted(CORES_TIPOS), key="f_tipos",
                           placeholder="Todos", max_selections=2)
    geracoes = sb.multiselect("Geração", sorted(df["geracao"].unique()), key="f_ger", placeholder="Todas")
    lendarios = sb.checkbox("Só lendários e míticos", key="f_lend")
    faixa = sb.slider("Total de status", TOTAL_MIN, TOTAL_MAX, key="f_faixa")
    sb.button("Limpar filtros", on_click=limpar_filtros, width="stretch")

    f = df
    if busca:
        f = f[f["nome"].str.contains(busca, case=False, regex=False)]
    for t in tipos:                       # E: cada tipo escolhido restringe mais
        f = f[(f["tipo1"] == t) | (f["tipo2"] == t)]
    if geracoes:
        f = f[f["geracao"].isin(geracoes)]
    if lendarios:
        f = f[f["lendario"]]
    return f[f["Total"].between(*faixa)]

#Mostra quantos pokemons passaram pelos filtros e apresenta a tabela
def pagina_pokedex(f):
    st.caption(f"{len(f)} de {len(df)} Pokémon")
    st.dataframe(f[["sprite", "id", "nome", "tipo1", "tipo2", "geracao", *ROT, "Total"]], hide_index=True,
                 width="stretch", height=350, column_config={"sprite": st.column_config.ImageColumn("Imagem")})
    if f.empty:
        st.warning("Nenhum Pokémon com esses filtros.")
        return
    e = repo.especie(int(st.selectbox("Ficha do Pokémon", f["id"].tolist(), format_func=fmt)))
    c1, c2 = st.columns([1, 2])
    with c1:
        st.image(e.sprite, width=200)
        st.subheader(e.nome_exibicao)
        st.markdown(badges(e.tipos), unsafe_allow_html=True)
        st.write(f"Geração {e.geracao} | {e.altura} m | {e.peso} kg")
        if e.lendario or e.mitico:
            st.write("⭐ Lendário/Mítico")
        st.markdown("**Habilidades**")
        for h in e.habilidades:
            desc = repo.habilidades.get(h["nome"], {}).get("descricao", "")
            st.write(f"**{bonito(h['nome'])}**{' (oculta)' if h['oculta'] else ''}: {desc}")
    with c2:
        plotar(radar([e]))


#Seção Gráficos da página Estatística: mostra gráficos com base nos filtros aplicados
def graficos(f):
    if f.empty:
        st.info("Ajuste os filtros para ver os gráficos.")
        return
    st.caption(f"Gráficos de {len(f)} Pokémon (respeitam os filtros da lateral).")

    longo = pd.concat([f[["geracao", "tipo1"]].rename(columns={"tipo1": "tipo"}),
                       f[["geracao", "tipo2"]].dropna().rename(columns={"tipo2": "tipo"})])
    cont = longo.groupby(["geracao", "tipo"]).size().reset_index(name="qtd")
    plotar(px.bar(cont, x="geracao", y="qtd", color="tipo", color_discrete_map=CORES_TIPOS,
                  title="Quantidade de Pokémon por tipo e geração"))

    c1, c2 = st.columns(2)
    with c1:
        plotar(px.line(f.groupby("geracao")["Total"].mean().reset_index(), x="geracao", y="Total", markers=True,
                       title="Média do total de status por geração"))
    with c2:
        plotar(px.scatter(f, x="peso", y="altura", color="tipo1", hover_name="nome", log_x=True, log_y=True,
                          color_discrete_map=CORES_TIPOS, title="Peso (kg) x altura (m), escala log"))

    status = st.selectbox("Ranking por status", [*ROT, "Total"], key="rank_status")
    top = f.nlargest(10, status).sort_values(status)
    fig = px.bar(top, x=status, y="nome", orientation="h", color="tipo1", color_discrete_map=CORES_TIPOS,
                 title=f"Top 10 em {status}")
    fig.update_yaxes(categoryorder="array", categoryarray=top["nome"].tolist())
    plotar(fig)


#Mostra a comparação de status de dois Pokémon
def pagina_comparar():
    ca, cb = st.columns(2)
    ea = repo.especie(int(ca.selectbox("Pokémon A", IDS, format_func=fmt, key="cmp_a")))
    eb = repo.especie(int(cb.selectbox("Pokémon B", IDS, format_func=fmt, key="cmp_b")))
    c1, c2 = st.columns(2)
    with c1:
        plotar(radar([ea, eb]))
    with c2:
        st.dataframe(pd.DataFrame(
            {f"{x.nome_exibicao} ({x.id})": [x.status[k] for k in ORDEM_STATUS] + [x.total_status] for x in (ea, eb)},
            index=[*ROT, "Total"]), width="stretch")
        for x in (ea, eb):
            st.markdown(f"**{x.nome_exibicao}** " + badges(x.tipos), unsafe_allow_html=True)


#Multiplicadores em símbolos legíveis
SIMBOLOS = {0.0: "0", 0.25: "¼", 0.5: "½", 1.0: "", 2.0: "2×", 4.0: "4×"}

#Usa um símbolo para cada multiplicador, ou o valor seguido de "×" se não for um dos padrões
def fmt_mult(v):
    return SIMBOLOS.get(v, f"{v:g}×")

#Usa uma cor de fundo diferente para cada multiplicador
def cor_mult(v):
    if v == 0:
        return "background-color:#1f1f1f;color:white"
    if v < 0.5:
        return "background-color:#2e7d32;color:white"
    if v < 1:
        return "background-color:#81c784;color:black"
    if v == 2:
        return "background-color:#ffb74d;color:black"
    if v > 2:
        return "background-color:#e53935;color:white"
    return ""

#Cria 6 espaços para escolher Pokémon e suas habilidades, e mostra a análise da equipe
def pagina_montador():
    st.caption("Escolha até 6 Pokémon e a habilidade de cada um.")
    colunas = st.columns(3)
    membros = []
    for i in range(6):
        with colunas[i % 3], st.container(border=True):
            id_sel = st.selectbox(f"Slot {i + 1}", [None, *IDS], key=f"slot_{i}",
                                  format_func=lambda x: "— vazio —" if x is None else fmt(x))
            if id_sel is None:
                continue
            esp = repo.especie(int(id_sel))
            hab = st.selectbox("Habilidade", [h["nome"] for h in esp.habilidades], format_func=bonito,
                               key=f"hab_{i}_{esp.id}")   # a chave muda com a espécie, resetando a habilidade
            st.image(esp.sprite, width=96)
            st.markdown(badges(esp.tipos), unsafe_allow_html=True)
            membros.append(Pokemon(esp, habilidade=hab))
    if not membros:
        st.info("Escolha pelo menos um Pokémon para ver a análise.")
        return
    #Mostra a análise da equipe (fraquezas, resistências, cobertura ofensiva e sugestão de próximo membro)
    equipe = Time(repo.tabela_tipos, membros)
    st.markdown("#### Dano recebido por tipo de ataque")
    st.dataframe(equipe.matriz_fraquezas().rename(columns=TIPOS_PT).style.map(cor_mult).format(fmt_mult),
                 width="stretch")
    st.caption("2× e 4× = fraqueza | ½ e ¼ = resistência | 0 = imune (inclui habilidades como Levitate).")
    st.dataframe(equipe.resumo_fraquezas().rename(columns=TIPOS_PT), width="stretch")
    alertas = equipe.alertas()
    for a in alertas:
        st.warning(a)
    if not alertas:
        st.success("Nenhuma fraqueza crítica encontrada.")

    st.markdown("#### Cobertura ofensiva (STAB)")
    cobertos = [TIPOS_PT[t] for t, v in equipe.cobertura_ofensiva().items() if v >= 2]
    sem = [TIPOS_PT[t] for t in equipe.tipos_sem_cobertura()]
    st.write(f"**Vantagem contra {len(cobertos)} de 18 tipos:** " + (", ".join(cobertos) or "nenhum"))
    if sem:
        st.write("**Sem vantagem contra:** " + ", ".join(sem))

    st.markdown("#### Sugestão de próximo membro")
    if len(membros) >= 6:
        st.info("O time já está completo.")
        return
    c1, c2 = st.columns(2)
    total_min = c1.slider("Total de status mínimo", 300, 600, step=10, key="mont_total")
    lendarios = c2.checkbox("Incluir lendários e míticos", key="mont_lend")
    sugestoes = equipe.sugerir_membro(repo.especies.values(), total_minimo=total_min, incluir_lendarios=lendarios)
    for col, (score, e) in zip(st.columns(5), sugestoes):
        with col:
            st.image(e.sprite, width=96)
            st.markdown(f"**{e.nome_exibicao}**")
            st.markdown(badges(e.tipos), unsafe_allow_html=True)
            st.caption(f"Total {e.total_status} | pontuação {score:.1f}")
    st.caption("A sugestão considera só tipos e status, não golpes nem evolução. "
               "Por isso pode sugerir Pokémon que ainda não evoluíram.")

#Constantes
PADRAO_1 = [6, 9, 3, 25, 130, 149]
PADRAO_2 = [248, 445, 94, 143, 65, 376]
DICAS = {0.0: "sem efeito", 0.25: "¼×", 0.5: "½×", 1.0: "1×", 2.0: "2×", 4.0: "4×"}

#Nome da natureza e seus efeitos
def fmt_natureza(n):
    sobe, desce = NATUREZAS[n]
    return f"{bonito(n)} (neutra)" if sobe is None else \
        f"{bonito(n)} (+{ROTULOS_STATUS[sobe]}, −{ROTULOS_STATUS[desce]})"

#Mostra o nome do golpe, seu tipo e poder
def fmt_golpe(nome):
    g = repo.golpe(nome)
    return f"{g.nome_exibicao} ({TIPOS_PT.get(g.tipo, g.tipo)}, poder {g.poder})"

#Monta os controles para configurar o pokemon que irá participar da batalha
def montar_pokemon(prefixo, titulo, id_padrao):
    SS.setdefault(f"{prefixo}_esp", id_padrao)
    SS.setdefault(f"{prefixo}_nivel", 50)
    with st.container(border=True):
        st.markdown(f"**{titulo}**")
        esp = repo.especie(int(st.selectbox("Pokémon", IDS, key=f"{prefixo}_esp", format_func=fmt)))
        c1, c2 = st.columns([1, 2])
        with c1:
            st.image(esp.sprite, width=110)
            st.markdown(badges(esp.tipos), unsafe_allow_html=True)
        with c2:
            nivel = st.slider("Nível", 1, 100, key=f"{prefixo}_nivel")
            natureza = st.selectbox("Natureza", list(NATUREZAS), key=f"{prefixo}_nat", format_func=fmt_natureza)
        # as chaves incluem o id da espécie: ao trocar de Pokémon, habilidade e golpes reiniciam
        habilidade = st.selectbox("Habilidade", [h["nome"] for h in esp.habilidades], format_func=bonito,
                                  key=f"{prefixo}_hab_{esp.id}")
        item = st.selectbox("Item", [None, *ITENS], key=f"{prefixo}_item",
                            format_func=lambda n: "Nenhum" if n is None else bonito(n))
        golpes = st.multiselect("Golpes (até 4)", [g.nome for g in repo.golpes_da_especie(esp, so_dano=True)],
                                max_selections=4, key=f"{prefixo}_gol_{esp.id}", format_func=fmt_golpe)
        previa = Pokemon(esp, nivel, natureza, habilidade).status
        st.caption(" | ".join(f"{ROTULOS_STATUS[k]} {previa[k]}" for k in ORDEM_STATUS))
    return Pokemon(esp, nivel, natureza, habilidade, item, [repo.golpe(n) for n in golpes])

#Sorteia uma equipe e preenche os campos dos widgets (roda como callback, antes de a página ser redesenhada).
#Com semente_base, o n-ésimo sorteio usa a semente (semente_base + n): a sequência de times é sempre a mesma.
#Sem semente_base, o sorteio é livre.
def sortear_equipe(prefixo, tamanho, semente_base=None):
    if semente_base is None:
        rng = random.Random()
    else:
        n = SS.get(f"sorteios_{prefixo}", 0)
        SS[f"sorteios_{prefixo}"] = n + 1
        rng = random.Random(semente_base + n)
    for i, p in enumerate(equipe_aleatoria(repo, tamanho, rng=rng)):
        k, eid = f"{prefixo}{i}", p.especie.id
        SS[f"{k}_esp"] = eid
        SS[f"{k}_nivel"] = p.nivel
        SS[f"{k}_nat"] = p.natureza
        SS[f"{k}_hab_{eid}"] = p.habilidade
        SS[f"{k}_item"] = p.item
        SS[f"{k}_gol_{eid}"] = [g.nome for g in p.golpes]

#Cria uma equipe
def montar_equipe(prefixo, titulo, tamanho, padroes, semente_base=None):
    st.markdown(f"#### {titulo}")
    st.button(f"Sortear {titulo.lower()}", key=f"sortear_{prefixo}", icon=":material/casino:",
              on_click=sortear_equipe, args=(prefixo, tamanho, semente_base))
    equipe = []
    for i, aba in enumerate(st.tabs([f"Pokémon {i + 1}" for i in range(tamanho)])):
        with aba:
            equipe.append(montar_pokemon(f"{prefixo}{i}", f"{titulo}, Pokémon {i + 1}", padroes[i]))
    return equipe

#Cria o 'motor' da batalha e guarda no estado da sessão
def nova_batalha(modo, eq1, eq2, nome1, nome2):
    bat = BatalhaEquipes(repo.tabela_tipos, eq1, eq2, nome1, nome2)
    SS.update(eq_bat=bat, eq_modo=modo, eq_ultimo=list(bat.log), eq_acao_j1=None, eq_fase="batalha")

#Escolhe os nomes dos lados e inicia a batalha
def iniciar(modo, eq1, eq2, tam2):
    nomes = ("Você", "Bot") if modo == "bot" else ("Jogador 1", "Jogador 2")
    nova_batalha(modo, eq1, eq2 or equipe_aleatoria(repo, tam2), *nomes)   # eq2 vazio = sortear o bot

#Trata a ação escolhida por um jogador ou pelo bot, e executa o turno
def agir(acao):
    bat = SS.eq_bat
    if SS.eq_modo == "bot":
        SS.eq_ultimo = bat.executar_turno(acao, bat.escolher_acao_bot(bat.lado2))
        if bat.lado2 in bat.pendentes:
            SS.eq_ultimo += bat.substituir(bat.lado2, bat.escolher_substituto_bot(bat.lado2))
    elif SS.eq_acao_j1 is None:
        SS.eq_acao_j1 = acao
    else:
        a1, SS.eq_acao_j1 = SS.eq_acao_j1, None
        SS.eq_ultimo = bat.executar_turno(a1, acao)

#Realiza a troca obrigatória do lado indicado
def substituir(numero_lado, indice):
    bat = SS.eq_bat
    SS.eq_ultimo += bat.substituir(bat.lado1 if numero_lado == 1 else bat.lado2, indice)

#Inicia outra batalha com as mesmas equipes
def revanche():
    bat = SS.eq_bat
    nova_batalha(SS.eq_modo, bat.lado1.pokemons, bat.lado2.pokemons, bat.lado1.nome, bat.lado2.nome)

#Inicia a montagem de novas equipes
def nova_montagem():
    SS.update(eq_fase="montagem", eq_acao_j1=None)

#Cria os botões para escolher o próximo Pokémon entre os que ainda estão vivos
def botoes_reservas(bat, lado, n, chave, callback, args):
    vivos = lado.reservas_vivas()
    colunas = st.columns(min(3, len(vivos)))
    for k, i in enumerate(vivos):
        r = lado.pokemons[i]
        colunas[k % len(colunas)].button(f"{r.nome} Nv.{r.nivel} ({r.hp_atual}/{r.hp_max})",
                                         key=f"{chave}_{bat.turno}_{n}_{i}", on_click=callback, args=args(i),
                                         width="stretch")

#Mostra os botões para escolher a ação do Pokémon ativo (golpe ou troca)
def menu_acoes(bat, lado):
    n = 1 if lado is bat.lado1 else 2
    p, adv = lado.ativo, bat.outro(lado).ativo
    if not bat.golpes_disponiveis(p):
        st.info("Sem PP em nenhum golpe: só resta Struggle.")
        st.button("Usar Struggle", key=f"mv_{bat.turno}_{n}_s", on_click=agir, args=(Acao("golpe", None),),
                  width="stretch")
    else:
        colunas = st.columns(2)
        for i, g in enumerate(p.golpes):
            with colunas[i % 2]:
                mult = bat.calc.efetividade(adv, g.tipo)
                dica = DICAS.get(mult, f"{mult:g}×")
                st.markdown(badges([g.tipo]) + f" <small>contra {adv.nome}: {dica}</small>", unsafe_allow_html=True)
                prec = g.precisao if g.precisao is not None else "—"
                st.button(f"{g.nome_exibicao} · Poder {g.poder} · Prec {prec} · PP {p.pp[g.nome]}/{g.pp or 5}",
                          key=f"mv_{bat.turno}_{n}_{i}", on_click=agir, args=(Acao("golpe", g),),
                          disabled=p.pp[g.nome] <= 0, width="stretch")
    if lado.reservas_vivas():
        st.markdown("**Trocar de Pokémon**")
        botoes_reservas(bat, lado, n, "tr", agir, lambda i: (Acao("trocar", indice=i),))

#Desenha a tela da batalha, mostrando os painéis dos Pokémon ativos, as ações disponíveis e o histórico
def tela_batalha():
    bat = SS.eq_bat
    l1, l2 = bat.lado1, bat.lado2
    for coluna, lado in zip(st.columns(2), (l1, l2)):
        with coluna:
            painel(lado.ativo, lado.nome)
            st.caption(" | ".join(
                f"{'✕' if p.derrotado else '▶' if i == lado.indice_ativo else '●'} {p.nome} {p.hp_atual}/{p.hp_max}"
                for i, p in enumerate(lado.pokemons)))

    if bat.terminou:
        v = bat.vencedor
        (st.success if SS.eq_modo == "duo" or v is l1 else st.error)(f"{v.nome} venceu em {bat.turno} turnos!")
        b1, b2 = st.columns(2)
        b1.button("Revanche (mesmas equipes)", on_click=revanche, width="stretch")
        b2.button("Montar novas equipes", on_click=nova_montagem, width="stretch")
    elif bat.pendentes:
        lado = bat.pendentes[0]
        n = 1 if lado is l1 else 2
        st.warning(f"{lado.nome}: {lado.ativo.nome} foi derrotado. Escolha o próximo Pokémon.")
        botoes_reservas(bat, lado, n, "sub", substituir, lambda i: (n, i))
    else:
        lado = l1
        if SS.eq_modo == "duo" and SS.eq_acao_j1 is not None:
            lado = l2
            st.info(f"{l1.nome} já escolheu. Passe o computador para {l2.nome}.")
        st.markdown(f"**Turno {bat.turno + 1}: {lado.nome}, escolha uma ação**")
        menu_acoes(bat, lado)
        st.button("Desistir / montar de novo", on_click=nova_montagem)

    st.markdown("#### O que aconteceu")
    with st.container(border=True):
        for linha in SS.eq_ultimo:
            st.write(linha)
    with st.expander("Histórico completo"):
        st.text("\n".join(bat.log))

#Decide se deve mostrar a batalha em andamento ou o formulário de montagem
def pagina_batalha():
    if SS.eq_fase == "batalha":
        tela_batalha()
        return
    st.caption("Cada equipe pode ter de 1 a 6 Pokémon, e os tamanhos podem ser diferentes. "
               "Com 1 Pokémon de cada lado, é uma batalha 1 contra 1.")
    modo_txt = st.radio("Modo", ["Contra o bot", "2 jogadores (mesmo computador)"], horizontal=True,
                        key="eq_modo_radio")
    modo = "bot" if modo_txt == "Contra o bot" else "duo"
    t1, t2 = ("Sua equipe", "Equipe do bot") if modo == "bot" else ("Equipe do Jogador 1", "Equipe do Jogador 2")

    cA, cB = st.columns(2)
    tam1 = cA.slider(f"Pokémon em: {t1}", 1, 6, key="eq_tam1")
    aleatorio = modo == "bot" and cB.checkbox("Sortear a equipe do bot", key="eq_aleat")
    tam2 = cB.slider(f"Pokémon em: {t2}", 1, 6, key="eq_tam2")

    eq1 = montar_equipe("t1_", t1, tam1, PADRAO_1)
    eq2 = None
    if aleatorio:
        st.info(f"O bot terá {tam2} Pokémon sorteados ao iniciar (nível 50, itens e golpes aleatórios).")
    else:
        eq2 = montar_equipe("t2_", t2, tam2, PADRAO_2)

    nomes = [(f"{t1}, Pokémon {i + 1}", p) for i, p in enumerate(eq1)]
    nomes += [(f"{t2}, Pokémon {i + 1}", p) for i, p in enumerate(eq2 or [])]
    faltando = [nome for nome, p in nomes if not p.golpes]
    if faltando:
        st.warning("Escolha pelo menos 1 golpe para: " + ", ".join(faltando))
    st.button("Iniciar batalha", type="primary", disabled=bool(faltando), on_click=iniciar,
              args=(modo, eq1, eq2, tam2))

#Resumo comparável de uma equipe: identifica o resultado que já foi calculado para ela
def assinatura(equipe):
    return tuple((p.especie.id, p.nivel, p.natureza, p.habilidade, p.item, tuple(g.nome for g in p.golpes))
                 for p in equipe)


#Formata uma fração como porcentagem com vírgula (0.092 -> 9,2%)
def pct(x):
    return f"{x * 100:.1f}%".replace(".", ",")


#Mostra o resultado da simulação: rosca de vitórias, métricas, intervalo de 95% e veredito
def mostrar_probabilidade(r):
    if r["prob1"] is None:
        st.warning("Nenhuma batalha terminou dentro do limite de turnos. Revise os golpes dos dois times.")
        return
    p, (baixo, alto) = r["prob1"], r["intervalo"]
    c1, c2 = st.columns(2)
    with c1:
        fig = px.pie(names=["Time 1", "Time 2"], values=[r["vitorias1"], r["vitorias2"]], hole=0.55)
        fig.update_traces(textinfo="percent+label")
        fig.update_layout(showlegend=False, height=300, margin=dict(l=10, r=10, t=10, b=10))
        plotar(fig)
    with c2:
        st.markdown(f"### Chance de o Time 1 vencer: {pct(p)}")
        m1, m2 = st.columns(2)
        m1.metric("Vitórias do Time 1", r["vitorias1"])
        m2.metric("Vitórias do Time 2", r["vitorias2"])
        m1.metric("Intervalo de 95%", f"{pct(baixo)} a {pct(alto)}")
        m2.metric("Turnos por batalha", f"{r['turnos_medios']:.1f}".replace(".", ","))
        if baixo > 0.5:
            st.success("O Time 1 é o favorito: o intervalo de 95% fica todo acima de 50%.")
        elif alto < 0.5:
            st.error("O Time 2 é o favorito: o intervalo de 95% fica todo abaixo de 50%.")
        else:
            st.info("Sem diferença clara: o intervalo inclui 50%. Aumente o número de batalhas para estreitá-lo.")
    st.caption(f"{r['vitorias1'] + r['vitorias2']} batalhas simuladas com a semente {r['seed']}. A batalha i usa a "
               "semente (semente + i), então os mesmos times com a mesma semente dão sempre o mesmo resultado. "
               "Os dois lados jogam como o bot (golpe de maior dano esperado e troca quando em desvantagem), "
               "então a chance vale para esse estilo de jogo.")
    if r["sem_fim"]:
        st.caption(f"{r['sem_fim']} batalhas passaram do limite de turnos e foram descartadas.")
    if p in (0.0, 1.0):
        st.caption("Um dos times venceu todas as simulações: a diferença entre eles é grande.")


#Seção Probabilidade: monta os dois times e calcula a chance de o Time 1 vencer o Time 2
def probabilidade():
    st.caption("Monte os dois times e veja a chance de o Time 1 vencer o Time 2. O app simula várias batalhas entre "
               "eles. O primeiro Pokémon de cada time começa em campo.")
    cA, cB = st.columns(2)
    tam1 = cA.slider("Pokémon no Time 1 (o seu)", 1, 6, key="prob_tam1")
    tam2 = cB.slider("Pokémon no Time 2 (adversário)", 1, 6, key="prob_tam2")
    eq1 = montar_equipe("p1_", "Time 1", tam1, PADRAO_1, semente_base=SEED_ESTATISTICA)
    eq2 = montar_equipe("p2_", "Time 2", tam2, PADRAO_2, semente_base=SEED_ESTATISTICA + 10_000)

    with st.expander("Opções da simulação"):
        n = st.slider("Batalhas simuladas", 200, 1000, step=100, key="prob_n")
        st.caption("Mais batalhas dão um intervalo mais estreito, mas demoram mais (times de 6 Pokémon levam "
                   "cerca de 1 segundo a cada 100 batalhas). A semente é fixa, então os mesmos times sempre dão o mesmo resultado, "
                   "e os sorteios de time seguem sempre a mesma sequência.")

    faltando = [f"{t}, Pokémon {i + 1}" for t, eq in (("Time 1", eq1), ("Time 2", eq2))
                for i, p in enumerate(eq) if not p.golpes]
    if faltando:
        st.warning("Escolha pelo menos 1 golpe para: " + ", ".join(faltando))

    chave = (assinatura(eq1), assinatura(eq2), n)
    cache = SS.prob_cache                      # resultados já calculados, por times + batalhas + semente
    if st.button("Calcular probabilidade", type="primary", disabled=bool(faltando)) and chave not in cache:
        with st.spinner(f"Simulando {n} batalhas..."):
            cache[chave] = simular_probabilidade(repo.tabela_tipos, eq1, eq2, n)
    if chave in cache:
        mostrar_probabilidade(cache[chave])
    else:
        st.info("Clique em “Calcular probabilidade” para simular as batalhas com estes times.")


#Página Estatística: o usuário escolhe entre as seções Gráficos e Probabilidade
def pagina_estatistica(f):
    st.radio("Seção", ["Gráficos", "Probabilidade"], horizontal=True, key="est_sub", label_visibility="collapsed")
    if SS.est_sub == "Gráficos":
        graficos(f)
    else:
        probabilidade()


#Ponto de entrada da interface: organiza a navegação e decide qual página desenhar
PAGINAS = ["Pokédex", "Estatística", "Comparar", "Montador de time", "Batalha"]
if SS.get("pagina") == "Gráficos":   # sessão aberta antes de a página ser renomeada
    SS.pagina = "Estatística"
st.sidebar.title("Menu")
pagina = st.sidebar.radio("Navegação", PAGINAS, key="pagina", label_visibility="collapsed")
# os filtros só valem na Pokédex e nos gráficos
f = filtros() if pagina == "Pokédex" or (pagina == "Estatística" and SS.est_sub == "Gráficos") else df

cab_titulo, cab_tema = st.columns([5, 1])
cab_titulo.title(pagina)
with cab_tema:
    aplicar_tema(seletor_tema())

if pagina == "Pokédex":
    pagina_pokedex(f)
elif pagina == "Estatística":
    pagina_estatistica(f)
elif pagina == "Comparar":
    pagina_comparar()
elif pagina == "Montador de time":
    pagina_montador()
else:
    pagina_batalha()
