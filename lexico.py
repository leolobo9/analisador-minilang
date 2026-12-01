"""
lexico.py — ESPECIFICAÇÃO DO ANALISADOR LÉXICO (papel do arquivo .flex).

O gerador PLY (módulo ply.lex) lê as definições abaixo — lista de tokens,
expressões regulares e ações — e gera automaticamente o analisador léxico,
que internamente é um autômato finito construído a partir das expressões
regulares (via módulo re do Python).

Evolução do trabalho anterior: no trabalho 2 o AFD léxico foi escrito à mão
(tabela de transições explícita). Aqui o mesmo conjunto de tokens é descrito
por expressões regulares e o autômato é GERADO pela ferramenta.

Linguagem-fonte: MiniLang (declarações tipadas, expressões aritméticas,
relacionais e lógicas, if/else, while, for, print e blocos com escopo).
"""

import ply.lex as lex

# ---------------------------------------------------------------------------
# Palavras reservadas: casam com a regra de identificador e são separadas
# por consulta a esta tabela (como no trabalho anterior).
# ---------------------------------------------------------------------------
reservadas = {
    "int": "INT", "float": "FLOAT", "bool": "BOOL", "string": "STRING",
    "if": "IF", "else": "ELSE", "while": "WHILE", "for": "FOR",
    "print": "PRINT", "true": "TRUE", "false": "FALSE",
}

tokens = [
    "ID", "NUM_INT", "NUM_REAL", "LIT_STRING",
    "MAIS", "MENOS", "VEZES", "DIVIDE", "MOD",
    "IGUAL", "DIFERENTE", "MENOR", "MENOR_IGUAL", "MAIOR", "MAIOR_IGUAL",
    "E", "OU", "NAO", "ATRIB",
    "ABRE_PAR", "FECHA_PAR", "ABRE_CHAVE", "FECHA_CHAVE", "PONTO_VIRGULA",
] + list(reservadas.values())

# Forma legível de cada token, usada nas mensagens de erro.
LEGIVEL = {
    "ID": "identificador", "NUM_INT": "número inteiro", "NUM_REAL": "número real",
    "LIT_STRING": "string", "MAIS": "'+'", "MENOS": "'-'", "VEZES": "'*'",
    "DIVIDE": "'/'", "MOD": "'%'", "IGUAL": "'=='", "DIFERENTE": "'!='",
    "MENOR": "'<'", "MENOR_IGUAL": "'<='", "MAIOR": "'>'", "MAIOR_IGUAL": "'>='",
    "E": "'&&'", "OU": "'||'", "NAO": "'!'", "ATRIB": "'='",
    "ABRE_PAR": "'('", "FECHA_PAR": "')'", "ABRE_CHAVE": "'{'",
    "FECHA_CHAVE": "'}'", "PONTO_VIRGULA": "';'", "$end": "fim do arquivo",
}
LEGIVEL.update({v: f"'{k}'" for k, v in reservadas.items()})

# ---------------------------------------------------------------------------
# Tokens simples (expressões regulares em string). O PLY ordena estas regras
# da expressão mais longa para a mais curta, garantindo o "maior casamento":
# '==' é reconhecido antes de '=', '<=' antes de '<', etc.
# ---------------------------------------------------------------------------
t_MAIS = r"\+"
t_MENOS = r"-"
t_VEZES = r"\*"
t_DIVIDE = r"/"
t_MOD = r"%"
t_IGUAL = r"=="
t_DIFERENTE = r"!="
t_MENOR_IGUAL = r"<="
t_MAIOR_IGUAL = r">="
t_MENOR = r"<"
t_MAIOR = r">"
t_E = r"&&"
t_OU = r"\|\|"
t_NAO = r"!"
t_ATRIB = r"="
t_ABRE_PAR = r"\("
t_FECHA_PAR = r"\)"
t_ABRE_CHAVE = r"\{"
t_FECHA_CHAVE = r"\}"
t_PONTO_VIRGULA = r";"

t_ignore = " \t\r"          # espaços são descartados


# ---------------------------------------------------------------------------
# Tokens com ação (funções). O PLY testa as funções na ordem em que aparecem.
# ---------------------------------------------------------------------------
def t_COMENTARIO_BLOCO(t):
    r"/\*(.|\n)*?\*/"
    t.lexer.lineno += t.value.count("\n")      # descartado, mas conta linhas


def t_COMENTARIO_LINHA(t):
    r"//[^\n]*"
    # descartado


def t_NUM_REAL(t):
    r"\d+\.\d+"
    t.value = float(t.value)
    return t


def t_NUM_INT(t):
    r"\d+"
    t.value = int(t.value)
    return t


def t_LIT_STRING(t):
    r'"([^"\\\n]|\\.)*"'
    bruto = t.value[1:-1]
    t.value = (bruto.replace(r"\n", "\n").replace(r"\t", "\t")
                    .replace(r"\"", '"').replace("\\\\", "\\"))
    return t


def t_STRING_NAO_TERMINADA(t):
    r'"([^"\\\n]|\\.)*'
    registrar_erro(t.lexer, t.lexpos, "string não terminada (falta a aspa de fechamento \")")


def t_ID(t):
    r"[A-Za-z_][A-Za-z0-9_]*"
    t.type = reservadas.get(t.value, "ID")
    return t


def t_novalinha(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


def t_COMENTARIO_NAO_FECHADO(t):
    r"/\*(.|\n)*"
    registrar_erro(t.lexer, t.lexpos, "comentário de bloco não fechado (falta '*/')")
    t.lexer.lineno += t.value.count("\n")


def t_error(t):
    c = t.value[0]
    if c == "&":
        msg = "operador incompleto '&' (esperado '&&')"
    elif c == "|":
        msg = "operador incompleto '|' (esperado '||')"
    else:
        msg = f"caractere inválido {c!r}"
    registrar_erro(t.lexer, t.lexpos, msg)
    t.lexer.skip(1)          # recuperação: descarta o caractere e continua


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def coluna(texto: str, lexpos: int) -> int:
    """Coluna (a partir de 1) de uma posição absoluta no texto."""
    ultimo_nl = texto.rfind("\n", 0, lexpos)
    return lexpos - ultimo_nl


def registrar_erro(lexer, lexpos, mensagem):
    linha = lexer.lexdata.count("\n", 0, lexpos) + 1
    lexer.erros.append(("léxico", linha, coluna(lexer.lexdata, lexpos), mensagem))


_LEXER_BASE = lex.lex()


def construir_lexer():
    """Devolve um analisador léxico novo (com lista de erros vazia)."""
    lx = _LEXER_BASE.clone()
    lx.lineno = 1
    lx.erros = []
    return lx


def tokenizar(codigo: str):
    """Executa só a etapa léxica. Devolve (tokens, erros)."""
    lx = construir_lexer()
    lx.input(codigo)
    toks = []
    while True:
        tok = lx.token()
        if not tok:
            break
        tok.coluna = coluna(codigo, tok.lexpos)
        toks.append(tok)
    return toks, lx.erros
