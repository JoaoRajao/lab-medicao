from __future__ import annotations

from pathlib import Path

import pytest

from labs.lab05_sqlite import impacto, robustez

DOCS = Path(__file__).resolve().parents[2] / "docs" / "lab05"


@pytest.fixture(scope="module")
def d():
    return impacto.carregar()


def test_custo_por_transacao_sai_da_vazao_mediana(d):
    coletas = robustez.carregar_coletas()
    e = coletas[(coletas["carga"] == "escrita") & (coletas["ambiente"] == impacto.CELULAR)]
    vazao = e[(e["journal_mode"] == "DELETE") & (e["synchronous"] == "FULL")]["ops_por_s"].median()
    cel = d["custo"].set_index("ambiente").loc[impacto.CELULAR]
    assert cel["ms_padrao"] == pytest.approx(1000 / vazao)
    assert (d["custo"]["economia_ms"] > 0).all()  # o WAL/FULL grava mais rapido em todos os ambientes medidos


def test_conta_do_cenario():
    # 1 ms x 3,6 milhoes de aparelhos x 1 gravacao por dia = 3.600 s = 1 hora
    assert impacto.horas_por_dia(1.0, 3.6e6) == pytest.approx(1.0)


def test_documento_de_impacto_esta_atualizado(d):
    assert (DOCS / "impacto.md").read_text(encoding="utf-8") == impacto.markdown(d)


def test_relatorio_final_usa_os_numeros_dos_dados(d):
    """Os numeros-chave do relatorio final (escrito a mao) conferidos contra os dados versionados."""
    texto = (DOCS / "relatorio_final.md").read_text(encoding="utf-8")
    n = impacto.numeros(d)
    comp = robustez.comparar_ambientes(robustez.replicacao(robustez.carregar_coletas())).set_index("codigo")
    p = n["padrao"]
    esperados = [
        f"{int(p['rodadas_com_perda'])} de {int(p['rodadas'])}",
        f"{int(n['normal']['rodadas_com_perda'])} de 20", f"até {int(n['normal']['perdidas_max'])}",
        f"{int(comp['mesma_direcao'].sum())} de {int(comp['ambientes'].sum())}",
        robustez._vezes(comp.loc["H-3", "razao_min"]), robustez._vezes(comp.loc["H-3", "razao_max"]),
        robustez._vezes(comp.loc["H-1", "razao_min"]), robustez._vezes(comp.loc["H-1", "razao_max"]),
        impacto._ms(n["eco_min"]), impacto._ms(n["eco_max"]), impacto._ms(n["cel"]["economia_ms"]),
        f"{robustez._n(n['cel']['economia_min_por_milhao'], 1)} minutos",
        f"{robustez._n(n['apple_h'], 0)} horas",
        f"{robustez._n(n['conc'].iloc[0]['telas_delete'], 0)} × 600",
        f"{robustez._n(n['conc'].iloc[1]['telas_delete'], 0)} × 600",
    ]
    faltando = [e for e in esperados if e not in texto]
    assert not faltando, faltando
