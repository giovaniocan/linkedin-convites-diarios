"""Presets das IAs, agendador e limpeza do relatorio de erro."""
import pytest


def test_nenhum_preset_de_ia_roda_shell(plataforma):
    claude = plataforma.PRESETS_IA["claude"]("claude", "py")
    assert "Bash" in claude[claude.index("--disallowedTools") + 1:]
    assert not [a for a in claude if a.startswith("Bash(")]
    gemini = plataforma.PRESETS_IA["gemini"]("gemini", "py")
    assert not [a for a in gemini if "yolo" in a]
    codex = plataforma.PRESETS_IA["codex"]("codex", "py")
    assert "danger-full-access" not in codex


def test_agendador_usa_horario_irregular_e_conserto_roda_na_hora(plataforma):
    assert plataforma._comando("convites")[-1] == "--agendado"
    assert "--agendado" not in plataforma._comando("convites", agendado=False)
    assert "--agendado" not in plataforma._comando("vigia")


@pytest.mark.parametrize("texto, nao_pode", [
    ('File "/home/victor/LinkedInConvites/convites.py"', "victor"),
    ("C:\\Users\\Victor\\LinkedInConvites\\x.py", "Victor"),
    ("C:\\\\Users\\\\Victor\\\\a.py", "Victor"),
    ("/Users/victor/LinkedInConvites", "victor"),
    ("https://www.linkedin.com/in/ana-souza", "ana-souza"),
    ('<button aria-label="Convidar Ana Souza para se conectar">', "Ana"),
])
def test_relatorio_de_erro_nao_leva_dado_pessoal(reportar, texto, nao_pode):
    assert nao_pode not in reportar.limpar(texto)


def test_relatorio_por_padrao_nao_usa_gh(reportar, monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(reportar, "PASTA", tmp_path)
    (tmp_path / "config.json").write_text('{"repo_issues": "dono/repo"}', encoding="utf-8")
    monkeypatch.setattr(reportar.shutil, "which", lambda n: "/usr/bin/gh")
    from types import SimpleNamespace
    monkeypatch.setattr(reportar, "subprocess", SimpleNamespace(run=lambda *a, **k: chamadas.append(a)))
    monkeypatch.setattr(reportar.webbrowser, "open", lambda url: chamadas.append(("navegador",)))
    monkeypatch.setattr("sys.argv", ["reportar.py", "teste"])
    reportar.main()
    assert chamadas == [("navegador",)]


@pytest.mark.parametrize("seletores, aceita", [
    ({"botao_conectar_css": ["[x]"], "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a"}, True),
    ({"botao_conectar_css": ["[x]"], "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a", "comando_ia": "x"}, False),
    ({"botao_conectar_css": "[x]", "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a"}, False),
    ({"botao_conectar_css": ["a" * 201], "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a"}, False),
    ({"botao_conectar_css": [], "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a"}, False),
    ({"botao_conectar_css": ["[x]\n"], "botao_conectar_texto": ["Conectar"],
      "botao_enviar_texto": ["Enviar"], "link_perfil_css": "a"}, False),
    (["nao", "e", "objeto"], False),
])
def test_vigia_so_aceita_seletores_no_formato(vigia, seletores, aceita):
    assert (vigia.problema_nos_seletores(seletores) is None) == aceita
