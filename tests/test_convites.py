"""Regras do robo que nao precisam de navegador: conexoes em comum, limites e horario irregular."""
from datetime import date

import pytest

HOJE = date(2026, 12, 8)  # terca


@pytest.mark.parametrize("texto, n", [
    ("5 conexões em comum", 5),
    ("Ana e mais 3 conexões em comum", 4),
    ("Ana, Bia & 2 other mutual connections", 4),
    ("Ana is a mutual connection", 1),
    ("Ana and Bia are mutual connections", 2),
    ("1.234 conexões em comum", 1234),
    ("Tech Recruiter em São Paulo", 0),
])
def test_conexoes_em_comum(convites, texto, n):
    assert convites.conexoes_em_comum(texto) == n


def estado(**kw):
    e = {"ultimo_dia": None, "divida": 0, "enviados": [], "bloqueado_ate": None}
    e.update(kw)
    return e


def test_primeiro_dia_deve_15(convites):
    e = estado()
    convites.atualizar_divida(e, HOJE)
    assert e["divida"] == 15 and convites.quantos_hoje(e, HOJE) == 15


def test_divida_tem_teto(convites):
    e = estado(ultimo_dia="2026-11-01")
    convites.atualizar_divida(e, HOJE)
    assert e["divida"] == convites.MAX_DIVIDA
    assert convites.quantos_hoje(e, HOJE) == convites.MAX_NUM_DIA


def test_teto_semanal(convites):
    enviados = [{"dia": "2026-12-05", "url": f"u{i}"} for i in range(95)]
    e = estado(ultimo_dia="2026-12-07", divida=30, enviados=enviados)
    assert convites.quantos_hoje(e, HOJE) == 5


def test_url_de_busca_so_segundo_grau(convites):
    url = convites.url_busca("tech recruiter", 2)
    assert "keywords=tech%20recruiter" in url and "page=2" in url
    assert "%5B%22S%22%5D" in url  # network=["S"]


@pytest.fixture
def esperas(convites, monkeypatch):
    lista = []
    monkeypatch.setattr(convites.time, "sleep", lista.append)
    monkeypatch.setattr(convites, "log", lambda m: None)
    return lista


def test_horario_irregular_fica_entre_0_e_o_maximo(convites, esperas):
    for _ in range(200):
        convites.esperar_horario_aleatorio(estado(), HOJE)
    assert len(esperas) == 200
    assert 0 <= min(esperas) and max(esperas) <= convites.ATRASO_MAX_MIN * 60
    assert max(esperas) - min(esperas) > 30 * 60  # varia de verdade


def test_nao_espera_sem_convite_para_hoje(convites, esperas):
    convites.esperar_horario_aleatorio(estado(ultimo_dia=HOJE.isoformat()), HOJE)
    convites.esperar_horario_aleatorio(estado(bloqueado_ate="2026-12-10"), HOJE)
    assert esperas == []


def test_atraso_tem_teto(convites):
    assert 0 <= convites.ATRASO_MAX_MIN <= 110
