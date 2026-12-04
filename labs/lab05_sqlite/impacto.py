"""Impacto do Lab05 (#125): o que o resultado significa para quem usa o SQLite.

A conta e feita por unidade (por transacao e por milhao de transacoes), com os numeros medidos em cada ambiente.
Os numeros publicos (aparelhos, bancos em uso) entram so como ordem de grandeza, num cenario com o parametro
explicito, e o texto separa o que foi medido do que e cenario e do que nao pode ser afirmado.

    python -m labs.lab05_sqlite.impacto   # gera data/processed/impacto_custo.csv e docs/lab05/impacto.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from labs.lab05_sqlite import producao, robustez

DOC = Path(__file__).resolve().parents[2] / "docs" / "lab05" / "impacto.md"
PADRAO, RECOMENDADA, RAPIDA = ("DELETE", "FULL"), ("WAL", "FULL"), ("WAL", "NORMAL")
CELULAR = "iPhone 11 · iOS"
GRAVACOES_POR_DIA = 1  # parametro do cenario: uma gravacao por aparelho por dia (conservador e facil de escalar)


@dataclass(frozen=True)
class Fonte:
    numero: float
    o_que: str
    fonte: str
    url: str
    data: str
    acesso: str


APARELHOS_APPLE = Fonte(2.5e9, "dispositivos Apple ativos na base instalada", "Apple — resultados do 1º trimestre "
                        "fiscal de 2026", "https://www.apple.com/newsroom/2026/01/apple-reports-first-quarter-results/",
                        "29/01/2026", "26/11/2026")
APARELHOS_ANDROID = Fonte(3e9, "dispositivos Android ativos por mês", "Google I/O 2022",
                          "https://blog.google/products-and-platforms/platforms/android/io22-multideviceworld/",
                          "11/05/2022", "26/11/2026")
BANCOS = Fonte(1e12, "arquivos de banco SQLite em uso (estimativa do fornecedor)", "SQLite — Most Widely Deployed",
               "https://www.sqlite.org/mostdeployed.html", "—", "26/11/2026")
FONTES = (BANCOS, APARELHOS_ANDROID, APARELHOS_APPLE)


# ------------------------------------------------------------------------------------------------- calculos
def custo_por_transacao(coletas: pd.DataFrame) -> pd.DataFrame:
    """Tempo por transacao de escrita (ms) em cada ambiente e configuracao, a partir da mediana da vazao."""
    e = coletas[coletas["carga"] == "escrita"]
    vazao = e.groupby(["ambiente", "journal_mode", "synchronous"], sort=False)["ops_por_s"].median()
    linhas = []
    for ambiente in dict.fromkeys(e["ambiente"]):
        ms = {c: 1000 / vazao[(ambiente, *c)] for c in (PADRAO, RECOMENDADA, RAPIDA)}
        economia = ms[PADRAO] - ms[RECOMENDADA]
        linhas.append({"ambiente": ambiente, "ms_padrao": ms[PADRAO], "ms_wal_full": ms[RECOMENDADA],
                       "ms_wal_normal": ms[RAPIDA], "economia_ms": economia,
                       "economia_min_por_milhao": economia * 1e6 / 1000 / 60,
                       "fracao_economizada": economia / ms[PADRAO]})
    return pd.DataFrame(linhas)


def horas_por_dia(economia_ms: float, aparelhos: float, gravacoes_por_dia: float = GRAVACOES_POR_DIA) -> float:
    """Cenario: horas de espera somadas por dia se cada aparelho fizesse `gravacoes_por_dia` gravacoes no padrao."""
    return economia_ms / 1000 * aparelhos * gravacoes_por_dia / 3600


def carregar() -> dict:
    coletas = robustez.carregar_coletas()
    dur = robustez.resumo_durabilidade(robustez.carregar_durabilidade())
    return {"custo": custo_por_transacao(coletas), "durabilidade": dur,
            "concorrencia": robustez.replica_concorrencia()}


def numeros(d: dict) -> dict:
    custo = d["custo"].set_index("ambiente")
    sist = d["durabilidade"][d["durabilidade"]["falha"] == "sistema"].set_index(["journal_mode", "synchronous"])
    conc = d["concorrencia"].set_index("ambiente")
    cel = custo.loc[CELULAR]
    return {
        "custo": custo, "cel": cel, "nb": custo.loc[robustez.REFERENCIA],
        "eco_min": custo["economia_ms"].min(), "eco_max": custo["economia_ms"].max(),
        "fracao_min": custo["fracao_economizada"].min(), "fracao_max": custo["fracao_economizada"].max(),
        "apple_h": horas_por_dia(cel["economia_ms"], APARELHOS_APPLE.numero),
        "android_h": horas_por_dia(cel["economia_ms"], APARELHOS_ANDROID.numero),
        "padrao": sist.loc[PADRAO], "wal": sist.loc[RECOMENDADA], "normal": sist.loc[RAPIDA],
        "conc": conc,
    }


# --------------------------------------------------------------------------------------------------- textos
_n, _pct = robustez._n, robustez._pct


def _ms(x: float) -> str:
    """Duas casas: a conta do cenario precisa ser refeita a mao com o mesmo numero que aparece no texto."""
    return f"{_n(x, 2)} ms"


def _bi(x: float) -> str:
    return f"{_n(x / 1e9, 1).replace(',0', '')} bilhões"


def producao_md() -> list[str]:
    linhas = ["| Quem | Alcance | journal | synchronous | Fonte |", "| --- | --- | --- | --- | --- |"]
    for c in producao.CONFIGURACOES:
        fonte = f"[{c.fonte}]({c.url})" if c.url else c.fonte
        linhas.append(f"| {c.software} | {c.alcance} | `{c.journal}` | {c.synchronous} | {fonte} |")
    return linhas


def markdown(d: dict) -> str:
    n = numeros(d)
    cel, nb = n["cel"], n["nb"]
    p, w, nr = n["padrao"], n["wal"], n["normal"]
    conc = n["conc"]
    tabela = ["| Ambiente | Padrão `DELETE/FULL` | `WAL/FULL` | Economia por gravação | Economia a cada 1 milhão de "
              "gravações |", "| --- | ---: | ---: | ---: | ---: |"]
    for a, r in n["custo"].iterrows():
        tabela.append(f"| {a} | {_ms(r['ms_padrao'])} | {_ms(r['ms_wal_full'])} | {_ms(r['economia_ms'])} "
                      f"({_pct(r['fracao_economizada'])}) | {_n(r['economia_min_por_milhao'], 1)} min |")
    telas = ["| Ambiente | Telas lidas em 3 s (de 600) com escrita em segundo plano: padrão × `WAL/FULL` | Pior leitura no "
             "padrão |", "| --- | ---: | ---: |"]
    for a, r in conc.iterrows():
        telas.append(f"| {a} | {_n(r['telas_delete'], 0)} × {_n(r['telas_wal'], 0)} | "
                     f"{_n(r['pior_delete_ms'], 0)} ms |")
    fontes = ["| Número | O que é | Fonte | Data do número | Acesso |", "| ---: | --- | --- | --- | --- |"]
    for f in FONTES:
        fontes.append(f"| {_bi(f.numero) if f.numero < 1e12 else 'mais de 1 trilhão'} | {f.o_que} | "
                      f"[{f.fonte}]({f.url}) | {f.data} | {f.acesso} |")

    return "\n".join([
        "# Lab05 — Impacto para quem usa o SQLite (#125)",
        "",
        "> Gerado por `python -m labs.lab05_sqlite.impacto` a partir dos dados versionados em "
        "`labs/lab05_sqlite/data/raw` e da pesquisa documental (`labs/lab05_sqlite/producao.py`). As contas usam a "
        "mediana da vazão de escrita de cada ambiente (30 blocos).",
        "",
        "## 1. Quem usa qual configuração (pesquisa documental)",
        "",
        f"Fontes oficiais, acesso em {producao.ACESSO}. A linha do Python foi verificada no ambiente do grupo.",
        "",
        *producao_md(),
        "",
        "**Leitura:** as duas maiores plataformas móveis **já usam WAL por padrão** (Android 9+ e Room; Apple Core "
        "Data desde o iOS 7), e o Firefox usa exatamente `WAL/FULL`, a configuração que o estudo recomenda. Quem "
        "fica no padrão `DELETE/FULL` é todo app que abre o SQLite sem configurar nada: apps desktop, servidores "
        "pequenos, scripts e qualquer programa Python que use o `sqlite3` da biblioteca padrão.",
        "",
        "## 2. O que o padrão custa: velocidade (medido)",
        "",
        "Tempo por gravação (uma transação com 1 `INSERT`) em cada ambiente:",
        "",
        *tabela,
        "",
        f"Trocar o padrão por `WAL/FULL` economiza de **{_ms(n['eco_min'])} a {_ms(n['eco_max'])} por gravação**, "
        f"ou seja, de **{_pct(n['fracao_min'])} a {_pct(n['fracao_max'])}** do tempo de cada gravação. No iPhone 11, "
        f"cada gravação cai de {_ms(cel['ms_padrao'])} para {_ms(cel['ms_wal_full'])}; a cada 1 milhão de gravações, "
        f"são **{_n(cel['economia_min_por_milhao'], 1)} minutos** a menos de espera. No notebook, "
        f"**{_n(nb['economia_min_por_milhao'], 1)} minutos** por milhão.",
        "",
        "## 3. O que o padrão custa: tela travada (medido)",
        "",
        *telas,
        "",
        "Com uma sincronização gravando em segundo plano, o padrão trava a leitura: um quadro de tela tem 16 ms, e a "
        "pior leitura do padrão levou centenas a milhares de milissegundos. Com `WAL/FULL`, todas as 600 telas foram "
        "lidas nos dois aparelhos.",
        "",
        "## 4. O que o padrão custa: dados perdidos (medido no Linux)",
        "",
        f"- **Padrão `DELETE/FULL`:** em **{int(p['rodadas_com_perda'])} de {int(p['rodadas'])}** quedas de energia "
        "simuladas, a última transação que o app já tinha confirmado ao usuário sumiu. Para quem usa o app, é o "
        "\"salvei e perdi\": a última mensagem, a última anotação, o último pedido.",
        f"- **`WAL/FULL`:** **{int(w['rodadas_com_perda'])} de {int(w['rodadas'])}**. A configuração mais rápida "
        "entre as duráveis também foi a que não perdeu nada.",
        f"- **`WAL/NORMAL`**, a mais rápida de todas: perdeu dados em **{int(nr['rodadas_com_perda'])} de "
        f"{int(nr['rodadas'])}** quedas, até **{int(nr['perdidas_max'])} transações** de uma vez. Só serve para "
        "dados que podem ser refeitos (cache, rascunho, telemetria).",
        "",
        "## 5. Ordem de grandeza (cenário, não medição)",
        "",
        *fontes,
        "",
        f"**A conta.** Se cada um dos {_bi(APARELHOS_APPLE.numero)} de dispositivos Apple fizesse **uma única "
        f"gravação por dia** no padrão em vez de `WAL/FULL`, com a economia medida no iPhone 11 "
        f"({_ms(cel['economia_ms'])}):",
        "",
        f"> {_ms(cel['economia_ms'])} × {_bi(APARELHOS_APPLE.numero)} × 1 por dia ÷ 3.600 s = "
        f"**{_n(n['apple_h'], 0)} horas de espera por dia**, somadas entre todos os aparelhos.",
        "",
        f"Com os {_bi(APARELHOS_ANDROID.numero)} de Android, supondo a mesma economia por gravação do iPhone 11, seriam **{_n(n['android_h'], 0)} horas por dia**. Um app "
        "real grava muito mais que uma vez por dia, então esse número cresce na mesma proporção. **É exatamente o "
        "custo que o Google e a Apple evitaram ao adotar o WAL como padrão**, e é o custo que continua recaindo em "
        "quem usa o SQLite sem configurar.",
        "",
        "## 6. O que não é possível afirmar",
        "",
        "- **Não** afirmamos quantas horas o mundo economiza: o cenário usa uma gravação por aparelho por dia como "
        "parâmetro explícito, e nem todo aparelho é um iPhone 11 nem todo app usa o SQLite do mesmo jeito.",
        "- **Não** somamos aparelhos Apple e Android nem tratamos esses números como usuários do SQLite: são bases "
        "diferentes, em datas diferentes (seção 1.2 da proposta).",
        "- **Não** medimos apps reais em produção, só cargas sintéticas que imitam o padrão de um app (transações "
        "pequenas, um escritor).",
        "- **Não** medimos o Android: não conseguimos um aparelho para a coleta. Para ele, contamos só com a "
        "documentação oficial (WAL por padrão) e com a direção dos efeitos, que se repetiu nos 6 ambientes medidos.",
        "- A perda de dados foi medida **só no Linux** (ext4). No iPhone e no macOS, o `FULL` não força a gravação "
        "física por padrão (`fullfsync`), então o comportamento numa queda pode ser diferente.",
        "- A plataforma não informa o `synchronous` que usa (Android e Apple: \"não informado\"), então não dá para "
        "dizer se esses aparelhos estão em `WAL/FULL` ou em `WAL/NORMAL`.",
        "",
    ])


def gerar(destino: Path = DOC) -> dict:
    d = carregar()
    d["custo"].to_csv(robustez.PROCESSADOS / "impacto_custo.csv", index=False, lineterminator="\n")
    destino.write_text(markdown(d), encoding="utf-8")
    return d


if __name__ == "__main__":
    gerar()
    print(f"gerado {DOC}")
