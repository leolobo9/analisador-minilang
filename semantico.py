"""
semantico.py — Tabela de símbolos e análise semântica.

A análise semântica percorre a árvore sintática (tradução dirigida pela
sintaxe) e, para cada nó, aplica as regras abaixo. A tabela de símbolos é
uma PILHA DE ESCOPOS: cada bloco { }, cada for e o programa inteiro abrem
um escopo; a busca por um nome começa no escopo mais interno e desce até o
global (escopo estático/léxico).

Regras semânticas (erros):
  S1  variável usada sem ter sido declarada (ou fora do seu escopo)
  S2  variável declarada duas vezes no mesmo escopo
  S3  tipo incompatível na declaração com inicialização ou na atribuição
  S4  operador aplicado a tipos inválidos
  S5  condição de if / while / for que não é do tipo bool

Regras semânticas (avisos, não impedem a aceitação):
  A1  variável lida antes de receber valor
  A2  variável declarada e nunca usada
  A3  declaração que oculta uma variável de escopo externo (shadowing)
  A4  divisão por zero literal
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from arvore import No

NUMERICOS = {"int", "float"}
ERRO = "erro"          # tipo usado para não propagar erros em cascata


@dataclass
class Simbolo:
    nome: str
    tipo: str
    escopo: str
    nivel: int
    linha: int
    coluna: int
    inicializado: bool = False
    usos: int = 0
    atribuicoes: int = 0


@dataclass
class Escopo:
    nome: str
    nivel: int
    simbolos: Dict[str, Simbolo] = field(default_factory=dict)


class TabelaSimbolos:
    def __init__(self):
        self.pilha: List[Escopo] = []
        self.todos: List[Simbolo] = []        # histórico (para exibir no final)
        self._contador = 0

    def abrir_escopo(self, descricao: str) -> Escopo:
        nivel = len(self.pilha)
        if nivel == 0:
            nome = "global"
        else:
            self._contador += 1
            nome = f"#{self._contador} {descricao}"
        esc = Escopo(nome, nivel)
        self.pilha.append(esc)
        return esc

    def fechar_escopo(self) -> Escopo:
        return self.pilha.pop()

    @property
    def atual(self) -> Escopo:
        return self.pilha[-1]

    def buscar_local(self, nome: str) -> Optional[Simbolo]:
        return self.atual.simbolos.get(nome)

    def buscar(self, nome: str) -> Optional[Simbolo]:
        for esc in reversed(self.pilha):
            if nome in esc.simbolos:
                return esc.simbolos[nome]
        return None

    def declarar(self, nome, tipo, linha, coluna, inicializado) -> Simbolo:
        s = Simbolo(nome, tipo, self.atual.nome, self.atual.nivel, linha, coluna, inicializado)
        self.atual.simbolos[nome] = s
        self.todos.append(s)
        return s


class AnalisadorSemantico:
    def __init__(self):
        self.tabela = TabelaSimbolos()
        self.erros: List[tuple] = []
        self.avisos: List[tuple] = []

    # ----------------------------------------------------------- relatórios
    def erro(self, no: No, regra: str, msg: str):
        self.erros.append(("semântico", no.linha, no.coluna, f"[{regra}] {msg}"))

    def aviso(self, no: No, regra: str, msg: str):
        self.avisos.append(("aviso", no.linha, no.coluna, f"[{regra}] {msg}"))

    # -------------------------------------------------------------- entrada
    def analisar(self, raiz: No):
        self.tabela.abrir_escopo("global")
        for cmd in raiz.filhos:
            self.visitar(cmd)
        self._fechar_escopo()
        self.erros.sort(key=lambda e: (e[1], e[2]))
        self.avisos.sort(key=lambda e: (e[1], e[2]))
        return self

    def visitar(self, no: No):
        metodo = getattr(self, "v_" + no.categoria)
        return metodo(no)

    def _fechar_escopo(self):
        esc = self.tabela.fechar_escopo()
        for s in esc.simbolos.values():
            if s.usos == 0:
                no = No("Declaracao", linha=s.linha, coluna=s.coluna)
                self.aviso(no, "A2", f"variável '{s.nome}' declarada e nunca usada")

    # ------------------------------------------------------------- comandos
    def v_Bloco(self, no, descricao="bloco"):
        self.tabela.abrir_escopo(f"{descricao} (linha {no.linha})")
        for cmd in no.filhos:
            self.visitar(cmd)
        self._fechar_escopo()

    def v_Vazio(self, no):
        return None

    def v_Declaracao(self, no):
        tipo_decl = no.extra
        tipo_expr = self.visitar(no.filhos[0]) if no.filhos else None
        if tipo_expr is not None and not self._compativel(tipo_decl, tipo_expr):
            self.erro(no, "S3", f"não é possível inicializar '{no.valor}' ({tipo_decl}) "
                                f"com um valor do tipo {tipo_expr}")
        existente = self.tabela.buscar_local(no.valor)
        if existente:
            self.erro(no, "S2", f"variável '{no.valor}' já declarada neste escopo "
                                f"(linha {existente.linha}, coluna {existente.coluna})")
            return
        externa = self.tabela.buscar(no.valor)
        if externa:
            self.aviso(no, "A3", f"'{no.valor}' oculta a variável de mesmo nome declarada "
                                 f"na linha {externa.linha} (escopo {externa.escopo})")
        s = self.tabela.declarar(no.valor, tipo_decl, no.linha, no.coluna,
                                 inicializado=bool(no.filhos))
        if no.filhos:
            s.atribuicoes += 1

    def v_Atribuicao(self, no):
        tipo_expr = self.visitar(no.filhos[0])
        s = self.tabela.buscar(no.valor)
        if s is None:
            self.erro(no, "S1", f"variável '{no.valor}' não declarada")
            return
        if not self._compativel(s.tipo, tipo_expr):
            self.erro(no, "S3", f"não é possível atribuir um valor do tipo {tipo_expr} "
                                f"a '{no.valor}' ({s.tipo})")
        s.inicializado = True
        s.atribuicoes += 1

    def v_Escreva(self, no):
        self.visitar(no.filhos[0])

    def _condicao(self, expr: No, comando: str):
        t = self.visitar(expr)
        if t not in ("bool", ERRO):
            self.erro(expr, "S5", f"a condição do {comando} deve ser do tipo bool, mas é {t}")

    def v_Se(self, no):
        self._condicao(no.filhos[0], "if")
        self.v_Bloco(no.filhos[1], "if")
        if len(no.filhos) == 3:
            senao = no.filhos[2]
            if senao.categoria == "Bloco":
                self.v_Bloco(senao, "else")
            else:
                self.visitar(senao)     # else if

    def v_Enquanto(self, no):
        self._condicao(no.filhos[0], "while")
        self.v_Bloco(no.filhos[1], "while")

    def v_Para(self, no):
        inicio, cond, passo, corpo = no.filhos
        self.tabela.abrir_escopo(f"for (linha {no.linha})")
        self.visitar(inicio)
        self._condicao(cond, "for")
        self.visitar(passo)
        self.v_Bloco(corpo, "corpo do for")
        self._fechar_escopo()

    # ----------------------------------------------------------- expressões
    def v_Literal(self, no):
        no.tipo = no.extra
        return no.tipo

    def v_Var(self, no):
        s = self.tabela.buscar(no.valor)
        if s is None:
            self.erro(no, "S1", f"variável '{no.valor}' não declarada")
            no.tipo = ERRO
            return ERRO
        s.usos += 1
        if not s.inicializado:
            self.aviso(no, "A1", f"variável '{no.valor}' pode estar sendo usada antes de "
                                 f"receber um valor")
        no.tipo = s.tipo
        return s.tipo

    def v_UnOp(self, no):
        t = self.visitar(no.filhos[0])
        if t == ERRO:
            no.tipo = ERRO
        elif no.valor == "!" and t == "bool":
            no.tipo = "bool"
        elif no.valor == "-" and t in NUMERICOS:
            no.tipo = t
        else:
            esperado = "bool" if no.valor == "!" else "int ou float"
            self.erro(no, "S4", f"operador '{no.valor}' espera {esperado}, mas recebeu {t}")
            no.tipo = ERRO
        return no.tipo

    def v_BinOp(self, no):
        te = self.visitar(no.filhos[0])
        td = self.visitar(no.filhos[1])
        op = no.valor
        if ERRO in (te, td):
            no.tipo = ERRO
            return ERRO
        tipo = None
        if op in ("+", "-", "*", "/"):
            if te in NUMERICOS and td in NUMERICOS:
                tipo = "float" if "float" in (te, td) else "int"
            elif op == "+" and te == td == "string":
                tipo = "string"                         # concatenação
        elif op == "%":
            if te == td == "int":
                tipo = "int"
        elif op in ("<", "<=", ">", ">="):
            if te in NUMERICOS and td in NUMERICOS:
                tipo = "bool"
        elif op in ("==", "!="):
            if (te in NUMERICOS and td in NUMERICOS) or te == td:
                tipo = "bool"
        elif op in ("&&", "||"):
            if te == td == "bool":
                tipo = "bool"
        if tipo is None:
            self.erro(no, "S4", f"operador '{op}' não pode ser aplicado a {te} e {td}")
            tipo = ERRO
        if op in ("/", "%") and no.filhos[1].categoria == "Literal" and no.filhos[1].valor == 0:
            self.aviso(no, "A4", "divisão por zero")
        no.tipo = tipo
        return tipo

    # ------------------------------------------------------------ auxiliares
    @staticmethod
    def _compativel(destino: str, origem: str) -> bool:
        if ERRO in (destino, origem):
            return True
        return destino == origem or (destino == "float" and origem == "int")


def analisar(raiz: No) -> AnalisadorSemantico:
    return AnalisadorSemantico().analisar(raiz)
