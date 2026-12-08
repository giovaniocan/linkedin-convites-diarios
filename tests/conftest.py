"""
Os testes rodam numa copia dos scripts em uma pasta temporaria, para nunca escrever log,
config ou estado dentro do repositorio (nem na pasta LinkedInConvites de verdade).

  pip install pytest playwright
  python -m playwright install chromium   # so para o teste da estrutura da pagina
  python -m pytest
"""
from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SCRIPTS = RAIZ / "scripts"


def copiar_scripts(destino: Path) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    for f in SCRIPTS.iterdir():
        if f.is_file():
            shutil.copy2(f, destino / f.name)
    return destino


@pytest.fixture(scope="session")
def pasta_robo(tmp_path_factory) -> Path:
    return copiar_scripts(tmp_path_factory.mktemp("robo"))


@pytest.fixture(scope="session")
def modulos(pasta_robo):
    os.environ["LINKEDIN_CONVITES_DIR"] = str(pasta_robo)
    sys.path.insert(0, str(pasta_robo))
    nomes = ("plataforma", "convites", "reportar", "vigia")
    for n in nomes:
        sys.modules.pop(n, None)
    yield {n: importlib.import_module(n) for n in nomes}
    sys.path.remove(str(pasta_robo))


@pytest.fixture(scope="session")
def plataforma(modulos):
    return modulos["plataforma"]


@pytest.fixture(scope="session")
def convites(modulos):
    return modulos["convites"]


@pytest.fixture(scope="session")
def reportar(modulos):
    return modulos["reportar"]


@pytest.fixture(scope="session")
def vigia(modulos):
    return modulos["vigia"]
