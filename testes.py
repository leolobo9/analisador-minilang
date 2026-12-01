"""
testes.py — Testes automatizados do analisador MiniLang.

Executar:  python testes.py
"""

import glob
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lexico        # noqa: E402
import sintatico     # noqa: E402
from analisador import aceito, analisar_codigo   # noqa: E402

PASTA = os.path.dirname(os.path.abspath(__file__))


def regras(r):
    """Códigos das regras semânticas violadas (S1..S5) e avisos (A1..A4)."""
    sem = r["semantico"]
    erros = [e[3][1:3] for e in sem.erros] if sem else []
    avisos = [e[3][1:3] for e in sem.avisos] if sem else []
    return erros, avisos


class TestLexico(unittest.TestCase):
    def test_tokens_e_posicoes(self):
        toks, erros = lexico.tokenizar('int x = 10;\nfloat y = 2.5; // fim\nif (x >= 3 && !ok) { }')
        self.assertEqual(erros, [])
        self.assertEqual([t.type for t in toks][:10],
                         ["INT", "ID", "ATRIB", "NUM_INT", "PONTO_VIRGULA",
                          "FLOAT", "ID", "ATRIB", "NUM_REAL", "PONTO_VIRGULA"])
        y = toks[6]
        self.assertEqual((y.value, y.lineno, y.coluna), ("y", 2, 7))
        self.assertIn("MAIOR_IGUAL", [t.type for t in toks])
        self.assertIn("E", [t.type for t in toks])

    def test_maior_casamento_e_reservadas(self):
        toks, _ = lexico.tokenizar("a==b != c <= d iff if")
        self.assertEqual([t.type for t in toks],
                         ["ID", "IGUAL", "ID", "DIFERENTE", "ID", "MENOR_IGUAL", "ID", "ID", "IF"])

    def test_comentarios_contam_linhas(self):
        toks, _ = lexico.tokenizar("/* um\ndois\n*/ x")
        self.assertEqual((toks[0].value, toks[0].lineno, toks[0].coluna), ("x", 3, 4))

    def test_erros_lexicos(self):
        casos = {"x = 3 @ 4;": "caractere inválido", 'string s = "aberta;': "string não terminada",
                 "a & b": "operador incompleto '&'", "a | b": "operador incompleto '|'",
                 "/* sem fim": "comentário de bloco não fechado"}
        for codigo, trecho in casos.items():
            with self.subTest(codigo=codigo):
                _, erros = lexico.tokenizar(codigo)
                self.assertTrue(any(trecho in e[3] for e in erros), erros)

    def test_varios_erros_lexicos_numa_execucao(self):
        _, erros = lexico.tokenizar("x = @;\ny = #;\n")
        self.assertEqual([(e[1], e[2]) for e in erros], [(1, 5), (2, 5)])


class TestSintatico(unittest.TestCase):
    def test_gramatica_sem_conflitos(self):
        self.assertFalse([m for m in sintatico.LOG_GERADOR.mensagens if "conflict" in m.lower()])

    def test_precedencia_e_associatividade(self):
        arv, _, err = sintatico.analisar("int x = 1 + 2 * 3 - 4;")
        self.assertEqual(err, [])
        expr = arv.filhos[0].filhos[0]
        self.assertEqual(expr.valor, "-")                      # (1 + (2*3)) - 4
        self.assertEqual(expr.filhos[0].valor, "+")
        self.assertEqual(expr.filhos[0].filhos[1].valor, "*")

    def test_logicos_precedencia(self):
        arv, _, _ = sintatico.analisar("bool b = true || false && !true;")
        expr = arv.filhos[0].filhos[0]
        self.assertEqual(expr.valor, "||")
        self.assertEqual(expr.filhos[1].valor, "&&")

    def test_estruturas(self):
        codigo = ("int i = 0;\nwhile (i < 3) { i = i + 1; }\n"
                  "for (int j = 0; j < 2; j = j + 1) { print(j); }\n"
                  "if (i == 3) { print(i); } else if (i > 3) { print(1); } else { print(0); }\n{ }")
        arv, el, es = sintatico.analisar(codigo)
        self.assertEqual((el, es), ([], []))
        self.assertEqual([c.categoria for c in arv.filhos],
                         ["Declaracao", "Enquanto", "Para", "Se", "Bloco"])
        self.assertEqual(arv.filhos[3].filhos[2].categoria, "Se")       # else if

    def test_for_com_partes_vazias(self):
        _, _, es = sintatico.analisar("int i = 0;\nfor (; i < 2; ) { i = i + 1; }")
        self.assertEqual(es, [])

    def test_erros_sintaticos(self):
        casos = [("int x = 10\nx = 1;", 2, "falta ';' no fim da linha 1"),
                 ("if (x > 1 { }", 1, "esperado: ')'"),
                 ("x = 3 + ;", 1, "esperado: uma expressão"),
                 ("int = 5;", 1, "esperado: identificador"),
                 ("while x { }", 1, "esperado: '('"),
                 ("int x = 1;\n{ x = 2;", 2, "fim inesperado do arquivo"),
                 ("int x = 1 < 2 < 3;", 1, "token inesperado '<'")]
        for codigo, linha, trecho in casos:
            with self.subTest(codigo=codigo):
                _, _, es = sintatico.analisar(codigo)
                self.assertTrue(es, codigo)
                self.assertEqual(es[0][1], linha)
                self.assertIn(trecho, es[0][3])

    def test_recuperacao_reporta_varios_erros(self):
        _, _, es = sintatico.analisar("int a = ;\nint b = 2;\nb = * 3;\nprint(b);")
        self.assertEqual([e[1] for e in es], [1, 3])

    def test_tabelas_lalr(self):
        import tempfile
        pasta = tempfile.mkdtemp()
        caminho = sintatico.gerar_tabelas_lalr(pasta)
        conteudo = open(caminho, encoding="utf-8").read()
        self.assertIn("state 0", conteudo)
        self.assertNotIn("conflict", conteudo.lower().replace("no conflicts", ""))


class TestSemantico(unittest.TestCase):
    def verificar(self, codigo, erros=(), avisos=None):
        r = analisar_codigo(codigo)
        self.assertIsNotNone(r["semantico"], (r["lexicos"], r["sintaticos"]))
        e, a = regras(r)
        self.assertEqual(sorted(e), sorted(erros), r["semantico"].erros)
        if avisos is not None:
            self.assertEqual(sorted(a), sorted(avisos), r["semantico"].avisos)
        return r

    def test_programa_valido(self):
        r = self.verificar("int x = 1;\nfloat y = x * 2.5;\nprint(y);", [], [])
        self.assertTrue(aceito(r))

    def test_nao_declarada(self):
        self.verificar("x = 1;", ["S1"])
        self.verificar("print(y);", ["S1"])

    def test_redeclaracao(self):
        self.verificar("int a = 1;\nint a = 2;\nprint(a);", ["S2"])

    def test_tipos_em_declaracao_e_atribuicao(self):
        self.verificar("int a = 2.5;\nprint(a);", ["S3"])
        self.verificar('int a = 1;\na = "x";\nprint(a);', ["S3"])
        self.verificar("float f = 3;\nprint(f);", [])                  # int → float ok
        self.verificar("bool b = 1;\nprint(b);", ["S3"])

    def test_operadores(self):
        self.verificar('string s = "a" + 1;\nprint(s);', ["S4"])
        self.verificar('string s = "a" + "b";\nprint(s);', [])            # concatenação
        self.verificar("int a = 5 % 2;\nprint(a);", [])
        self.verificar("float a = 5.0 % 2;\nprint(a);", ["S4"])
        self.verificar("bool b = 1 && true;\nprint(b);", ["S4"])
        self.verificar("bool b = !3;\nprint(b);", ["S4"])
        self.verificar('int a = -"x";\nprint(a);', ["S4"])
        self.verificar('bool b = 2 == "2";\nprint(b);', ["S4"])
        self.verificar("bool b = 2 == 2.0;\nprint(b);", [])

    def test_condicoes(self):
        self.verificar("int a = 1;\nif (a) { }", ["S5"])
        self.verificar("int a = 1;\nwhile (a + 1) { }", ["S5"])
        self.verificar("for (int i = 0; i; i = i + 1) { }", ["S5"])

    def test_escopo(self):
        self.verificar("{ int a = 1; print(a); }\nprint(a);", ["S1"])
        self.verificar("for (int i = 0; i < 2; i = i + 1) { }\nprint(i);", ["S1"])
        self.verificar("if (true) { int a = 1; print(a); } else { int a = 2; print(a); }", [], [])

    def test_shadowing(self):
        r = self.verificar("int x = 1;\n{ int x = 2; print(x); }\nprint(x);", [], ["A3"])
        simbolos = r["semantico"].tabela.todos
        self.assertEqual([(s.nome, s.nivel) for s in simbolos], [("x", 0), ("x", 1)])

    def test_avisos(self):
        self.verificar("int a;\nprint(a);", [], ["A1"])
        self.verificar("int a = 1;", [], ["A2"])
        self.verificar("int a = 1 / 0;\nprint(a);", [], ["A4"])

    def test_sem_cascata(self):
        # 'x' não declarada gera UM erro, não um para cada operador acima dele
        self.verificar("int a = x + 1 * 2;\nprint(a);", ["S1"])

    def test_tabela_de_simbolos(self):
        r = self.verificar("int a = 1;\nfor (int i = 0; i < a; i = i + 1) { float f = i; print(f); }",
                           [], [])
        tab = {(s.nome, s.escopo.split(" (")[0]): s for s in r["semantico"].tabela.todos}
        self.assertEqual(set(tab), {("a", "global"), ("i", "#1 for"), ("f", "#2 corpo do for")})
        i = tab[("i", "#1 for")]
        # i é lido 3 vezes (i < a, i + 1, f = i) e recebe valor 2 vezes (= 0, = i + 1)
        self.assertEqual((i.tipo, i.nivel, i.linha, i.usos, i.atribuicoes), ("int", 1, 2, 3, 2))


class TestExemplos(unittest.TestCase):
    def test_arquivos_de_exemplo(self):
        arquivos = sorted(glob.glob(os.path.join(PASTA, "exemplos", "*.mini")))
        self.assertGreaterEqual(len(arquivos), 6)
        for arq in arquivos:
            with self.subTest(arquivo=os.path.basename(arq)):
                r = analisar_codigo(open(arq, encoding="utf-8").read())
                self.assertEqual(aceito(r), os.path.basename(arq).startswith("valido"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
