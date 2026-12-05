"""Sobe a versão de correção (X.Y.Z -> X.Y.Z+1) em todos os arquivos que guardam a versão, para o PR do Dependabot.

Uso: python3 .github/scripts/subir-versao.py "título do PR"   (grava e imprime a versão nova)
     python3 .github/scripts/subir-versao.py --ler            (só imprime a versão atual)
"""

import datetime
import re
import sys

PREFIXO = "v"
ARQUIVOS = {
    "pyproject.toml": 'version = "{v}"',
    "src/kcode_pulse/__init__.py": '__version__ = "{v}"',
    "packaging/installer.iss": '#define AppVersion "{v}"',
}


def ler(caminho):
    return open(caminho, encoding="utf-8").read()


def escrever(caminho, texto):
    open(caminho, "w", encoding="utf-8", newline="\n").write(texto)


def atual_():
    return re.search(r'__version__ = "([\d.]+)"', ler("src/kcode_pulse/__init__.py")).group(1)


if __name__ == "__main__":
    atual = atual_()
    if sys.argv[1:2] == ["--ler"]:
        print(atual)
        sys.exit(0)
    titulo = sys.argv[1] if len(sys.argv) > 1 else "dependências"
    x, y, z = (int(n) for n in atual.split("."))
    nova = f"{x}.{y}.{z + 1}"
    for caminho, modelo in ARQUIVOS.items():
        texto = ler(caminho)
        antes, depois = modelo.format(v=atual), modelo.format(v=nova)
        if antes not in texto:
            sys.exit(f'{caminho}: não achei "{antes}"')
        escrever(caminho, texto.replace(antes, depois, 1))
    hoje = datetime.date.today().isoformat()
    entrada = (
        f"## [{PREFIXO}{nova}] — {hoje}\n\n### Dependências\n\n"
        f"- Atualizadas automaticamente pelo Dependabot: {titulo}\n\n"
    )
    texto = ler("CHANGELOG.md")
    i = texto.find("\n## [")
    escrever("CHANGELOG.md", texto[: i + 1] + entrada + texto[i + 1 :] if i >= 0 else texto + "\n" + entrada)
    print(nova)
