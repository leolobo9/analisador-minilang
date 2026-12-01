"""
sintatico.py — ESPECIFICAÇÃO DO ANALISADOR SINTÁTICO (papel do arquivo .cup).

O gerador PLY (módulo ply.yacc) lê as regras da gramática livre de contexto
escritas nas docstrings das funções p_* e gera um analisador LALR(1) — um
autômato com pilha determinístico, com tabelas ACTION/GOTO. Cada função é a
AÇÃO SEMÂNTICA da regra: monta o nó correspondente da árvore sintática.

A gramática é estratificada por precedência (ou < e < igualdade < relacional
< soma < produto < unário < primário), por isso não há conflitos
shift/reduce nem reduce/reduce. Isso é verificado pelos testes.

Recuperação de erros: a regra  cmd → error ';'  faz o analisador descartar
tokens até o próximo ';' e continuar, permitindo reportar vários erros
sintáticos numa única execução.
"""

import ply.yacc as yacc

from arvore import No
from lexico import LEGIVEL, coluna, construir_lexer, tokens  # noqa: F401  (tokens é usado pelo PLY)

start = "programa"

# Estado da análise em andamento (o PLY chama p_error sem contexto próprio).
_estado = {"erros": [], "texto": ""}


def _pos(p, i):
    """(linha, coluna) do i-ésimo símbolo terminal de uma produção."""
    return p.lineno(i), coluna(_estado["texto"], p.lexpos(i))


# =============================================================== Programa
def p_programa(p):
    "programa : lista_cmds"
    p[0] = No("Programa", p[1], linha=1, coluna=1)


def p_lista_cmds(p):
    "lista_cmds : lista_cmds cmd"
    p[0] = p[1] + ([p[2]] if p[2] is not None else [])


def p_lista_cmds_vazia(p):
    "lista_cmds : vazio"
    p[0] = []


def p_vazio(p):
    "vazio :"
    p[0] = None


# =============================================================== Comandos
def p_cmd_simples(p):
    """cmd : declaracao PONTO_VIRGULA
           | atribuicao PONTO_VIRGULA
           | escreva PONTO_VIRGULA"""
    p[0] = p[1]


def p_cmd_estruturado(p):
    """cmd : se
           | enquanto
           | para
           | bloco"""
    p[0] = p[1]


def p_cmd_erro(p):
    "cmd : error PONTO_VIRGULA"
    p[0] = None          # recuperação: o comando com erro é descartado


def p_declaracao(p):
    "declaracao : tipo ID"
    lin, col = _pos(p, 2)
    p[0] = No("Declaracao", valor=p[2], extra=p[1], linha=lin, coluna=col)


def p_declaracao_init(p):
    "declaracao : tipo ID ATRIB expr"
    lin, col = _pos(p, 2)
    p[0] = No("Declaracao", [p[4]], valor=p[2], extra=p[1], linha=lin, coluna=col)


def p_tipo(p):
    """tipo : INT
            | FLOAT
            | BOOL
            | STRING"""
    p[0] = p[1]


def p_atribuicao(p):
    "atribuicao : ID ATRIB expr"
    lin, col = _pos(p, 1)
    p[0] = No("Atribuicao", [p[3]], valor=p[1], linha=lin, coluna=col)


def p_escreva(p):
    "escreva : PRINT ABRE_PAR expr FECHA_PAR"
    lin, col = _pos(p, 1)
    p[0] = No("Escreva", [p[3]], linha=lin, coluna=col)


def p_se(p):
    "se : IF ABRE_PAR expr FECHA_PAR bloco"
    lin, col = _pos(p, 1)
    p[0] = No("Se", [p[3], p[5]], linha=lin, coluna=col)


def p_se_senao(p):
    """se : IF ABRE_PAR expr FECHA_PAR bloco ELSE bloco
          | IF ABRE_PAR expr FECHA_PAR bloco ELSE se"""
    lin, col = _pos(p, 1)
    p[0] = No("Se", [p[3], p[5], p[7]], linha=lin, coluna=col)


def p_enquanto(p):
    "enquanto : WHILE ABRE_PAR expr FECHA_PAR bloco"
    lin, col = _pos(p, 1)
    p[0] = No("Enquanto", [p[3], p[5]], linha=lin, coluna=col)


def p_para(p):
    "para : FOR ABRE_PAR para_inicio PONTO_VIRGULA expr PONTO_VIRGULA para_passo FECHA_PAR bloco"
    lin, col = _pos(p, 1)
    p[0] = No("Para", [p[3], p[5], p[7], p[9]], linha=lin, coluna=col)


def p_para_inicio(p):
    """para_inicio : declaracao
                   | atribuicao"""
    p[0] = p[1]


def p_para_passo(p):
    "para_passo : atribuicao"
    p[0] = p[1]


def p_para_opcional_vazio(p):
    """para_inicio : vazio
       para_passo : vazio"""
    p[0] = No("Vazio")


def p_bloco(p):
    "bloco : ABRE_CHAVE lista_cmds FECHA_CHAVE"
    lin, col = _pos(p, 1)
    p[0] = No("Bloco", p[2], linha=lin, coluna=col)


# ============================================================ Expressões
def p_binaria(p):
    """expr : expr OU expr_e
       expr_e : expr_e E igualdade
       igualdade : igualdade IGUAL relacional
                 | igualdade DIFERENTE relacional
       relacional : soma MENOR soma
                  | soma MENOR_IGUAL soma
                  | soma MAIOR soma
                  | soma MAIOR_IGUAL soma
       soma : soma MAIS produto
            | soma MENOS produto
       produto : produto VEZES unario
               | produto DIVIDE unario
               | produto MOD unario"""
    lin, col = _pos(p, 2)
    p[0] = No("BinOp", [p[1], p[3]], valor=p[2], linha=lin, coluna=col)


def p_repassa(p):
    """expr : expr_e
       expr_e : igualdade
       igualdade : relacional
       relacional : soma
       soma : produto
       produto : unario
       unario : primario"""
    p[0] = p[1]


def p_unario(p):
    """unario : NAO unario
              | MENOS unario"""
    lin, col = _pos(p, 1)
    p[0] = No("UnOp", [p[2]], valor=p[1], linha=lin, coluna=col)


def p_primario_literal(p):
    """primario : NUM_INT
                | NUM_REAL
                | LIT_STRING
                | TRUE
                | FALSE"""
    lin, col = _pos(p, 1)
    tipo_tok = p.slice[1].type
    tipo = {"NUM_INT": "int", "NUM_REAL": "float", "LIT_STRING": "string",
            "TRUE": "bool", "FALSE": "bool"}[tipo_tok]
    valor = {"TRUE": True, "FALSE": False}.get(tipo_tok, p[1])
    p[0] = No("Literal", valor=valor, extra=tipo, linha=lin, coluna=col)


def p_primario_id(p):
    "primario : ID"
    lin, col = _pos(p, 1)
    p[0] = No("Var", valor=p[1], linha=lin, coluna=col)


def p_primario_par(p):
    "primario : ABRE_PAR expr FECHA_PAR"
    p[0] = p[2]


# ================================================================ Erros
_FECHAMENTOS = ["PONTO_VIRGULA", "FECHA_PAR", "FECHA_CHAVE", "ABRE_PAR", "ABRE_CHAVE", "ATRIB", "ID"]
_OPERADORES = {"MAIS", "MENOS", "VEZES", "DIVIDE", "MOD", "IGUAL", "DIFERENTE", "MENOR",
               "MENOR_IGUAL", "MAIOR", "MAIOR_IGUAL", "E", "OU"}
_INICIO_EXPR = {"NUM_INT", "NUM_REAL", "LIT_STRING", "TRUE", "FALSE", "ID", "ABRE_PAR", "NAO"}


def _aceita(pilha, terminal):
    """Simula o autômato LALR (pilha de estados + ACTION/GOTO) para saber se
    `terminal` poderia ser lido agora. Evita sugestões falsas causadas pelas
    reduções por omissão das tabelas LALR."""
    pilha = list(pilha)
    for _ in range(1000):
        acao = _PARSER.action[pilha[-1]].get(terminal)
        if acao is None:
            return False
        if acao >= 0:                 # shift (ou aceitação)
            return True
        prod = _PARSER.productions[-acao]    # reduce
        if prod.len:
            del pilha[-prod.len:]
        destino = _PARSER.goto[pilha[-1]].get(prod.name)
        if destino is None:
            return False
        pilha.append(destino)
    return False


def _dica_esperados():
    pilha = _PARSER.statestack or [0]
    candidatos = set(tokens) | {"$end"}
    esperados = {t for t in candidatos if _aceita(pilha, t)}
    if not esperados:
        return ""
    cobertos = set()
    if "NUM_INT" in esperados:
        cobertos |= {"ID", "ABRE_PAR"}          # já ditos por "uma expressão"
    if "IF" in esperados:
        cobertos |= {"ID", "ABRE_CHAVE"}        # já ditos por "início de comando"
    partes = [LEGIVEL[t] for t in _FECHAMENTOS if t in esperados and t not in cobertos]
    if "NUM_INT" in esperados:
        partes.append("uma expressão (número, variável ou '(')")
    if "IF" in esperados:
        partes.append("início de comando")
    if "$end" in esperados:
        partes.append("fim do arquivo")
    if not partes:
        partes = sorted(LEGIVEL.get(t, t) for t in esperados)
    texto = " ou ".join(dict.fromkeys(partes))
    if esperados & _OPERADORES and "NUM_INT" not in esperados:
        texto += " (ou um operador)"
    return "; esperado: " + texto


def p_error(tok):
    dica = _dica_esperados()
    estado = _PARSER.statestack[-1] if _PARSER.statestack else 0
    anterior = _estado.get("anterior")
    texto = _estado["texto"]
    if tok is None:
        linha = texto.rstrip("\n").count("\n") + 1
        col = len(texto.rstrip("\n")) - texto.rstrip("\n").rfind("\n")
        _estado["erros"].append(("sintático", linha, col, "fim inesperado do arquivo" + dica))
        return
    falta_pv = (anterior is not None and anterior.lineno < tok.lineno
                and _aceita(_PARSER.statestack or [estado], "PONTO_VIRGULA"))
    if falta_pv:
        msg = (f"falta ';' no fim da linha {anterior.lineno} "
               f"(depois de '{anterior.value}'); encontrado '{tok.value}' na linha seguinte")
    else:
        lexema = tok.value if tok.type != "LIT_STRING" else f'"{tok.value}"'
        nome = LEGIVEL.get(tok.type, tok.type)
        extra = "" if nome == f"'{lexema}'" else f" ({nome})"
        msg = f"token inesperado '{lexema}'{extra}{dica}"
    _estado["erros"].append(("sintático", tok.lineno, coluna(texto, tok.lexpos), msg))


# ====================================================== Construção/uso
class _ColetorLog:
    """Coleta os avisos do gerador (ex.: conflitos), em vez de imprimi-los."""
    def __init__(self):
        self.mensagens = []

    def _add(self, msg, *args, **kw):
        self.mensagens.append(msg % args if args else msg)

    debug = info = warning = error = critical = _add


LOG_GERADOR = _ColetorLog()
_PARSER = yacc.yacc(debug=False, write_tables=False, errorlog=LOG_GERADOR)


def analisar(codigo: str, depurar=None):
    """Executa léxico + sintático. Devolve (arvore, erros_lexicos, erros_sintaticos)."""
    lx = construir_lexer()
    _estado["erros"] = []
    _estado["texto"] = codigo
    _estado["anterior"] = None
    _estado["atual"] = None
    proximo = lx.token

    def token_com_memoria():          # guarda o token anterior (para as dicas de erro)
        _estado["anterior"] = _estado["atual"]
        _estado["atual"] = proximo()
        return _estado["atual"]

    lx.token = token_com_memoria
    arvore = _PARSER.parse(codigo, lexer=lx, debug=depurar)
    return arvore, list(lx.erros), list(_estado["erros"])


def gerar_tabelas_lalr(pasta: str) -> str:
    """Gera o arquivo parser.out (estados e tabelas LALR) na pasta indicada."""
    import os
    os.makedirs(pasta, exist_ok=True)
    yacc.yacc(debug=True, write_tables=False, outputdir=pasta,
              debugfile="parser.out", errorlog=_ColetorLog())
    return os.path.join(pasta, "parser.out")
