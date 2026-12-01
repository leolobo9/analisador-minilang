"""
arvore.py — Nós da árvore sintática abstrata (AST), impressão em texto e
exportação para Graphviz (DOT).

Cada nó guarda: o tipo de construção (categoria), um valor opcional
(nome da variável, operador, literal...), os filhos, a posição
(linha/coluna) no código-fonte e, depois da análise semântica, o tipo
de dado calculado (atributo `tipo`).
"""

from typing import List, Optional


class No:
    __slots__ = ("categoria", "valor", "filhos", "linha", "coluna", "tipo", "extra")

    def __init__(self, categoria: str, filhos: Optional[List["No"]] = None,
                 valor=None, linha: int = 0, coluna: int = 0, extra=None):
        self.categoria = categoria
        self.valor = valor
        self.filhos = [f for f in (filhos or []) if f is not None]
        self.linha = linha
        self.coluna = coluna
        self.tipo = None        # preenchido pela análise semântica
        self.extra = extra      # informação auxiliar (ex.: tipo declarado)

    # ------------------------------------------------------------------ texto
    def rotulo(self) -> str:
        c, v = self.categoria, self.valor
        if c == "Declaracao":
            txt = f"Declaracao {self.extra} {v}"
        elif c == "Literal":
            txt = f'Literal "{v}"' if self.extra == "string" else f"Literal {_fmt(v)}"
        elif v is not None:
            txt = f"{c} {v}"
        else:
            txt = c
        if self.tipo and c in ("Literal", "Var", "BinOp", "UnOp"):
            txt += f" : {self.tipo}"
        if self.linha:
            txt += f"  [{self.linha}:{self.coluna}]"
        return txt

    def __repr__(self):
        return f"No({self.rotulo()})"


def _fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def imprimir(no: No, prefixo: str = "", ultimo: bool = True, raiz: bool = True) -> str:
    """Desenha a árvore com caracteres de caixa (├── └──)."""
    linhas = []
    if raiz:
        linhas.append(no.rotulo())
    else:
        linhas.append(prefixo + ("└── " if ultimo else "├── ") + no.rotulo())
    novo_prefixo = prefixo if raiz else prefixo + ("    " if ultimo else "│   ")
    for i, f in enumerate(no.filhos):
        linhas.append(imprimir(f, novo_prefixo, i == len(no.filhos) - 1, False))
    return "\n".join(linhas)


def contar(no: No) -> int:
    return 1 + sum(contar(f) for f in no.filhos)


# ------------------------------------------------------------------- Graphviz
_CORES = {
    "Programa": "#e8e8e8", "Bloco": "#e8e8e8",
    "Declaracao": "#d6e6ff", "Atribuicao": "#d6e6ff", "Escreva": "#d6e6ff",
    "Se": "#ffe2c4", "Enquanto": "#ffe2c4", "Para": "#ffe2c4",
    "BinOp": "#e3f4dc", "UnOp": "#e3f4dc",
    "Literal": "#fff6c9", "Var": "#fff6c9",
}


def para_dot(raiz: No, titulo: str = "") -> str:
    linhas = ["digraph AST {",
              '  graph [fontname="Helvetica", labelloc=t, fontsize=16, nodesep=0.25, ranksep=0.35];',
              '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=12, color="#555555"];',
              '  edge [color="#777777", arrowsize=0.6];']
    if titulo:
        linhas.append(f'  label="{titulo}";')
    cont = [0]

    def visita(no):
        meu = f"n{cont[0]}"
        cont[0] += 1
        rot = no.rotulo().replace('"', '\\"').replace("  [", "\\n[")
        cor = _CORES.get(no.categoria, "#ffffff")
        linhas.append(f'  {meu} [label="{rot}", fillcolor="{cor}"];')
        for f in no.filhos:
            filho = visita(f)
            linhas.append(f"  {meu} -> {filho};")
        return meu

    visita(raiz)
    linhas.append("}")
    return "\n".join(linhas)
