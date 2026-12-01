#!/usr/bin/env python3
"""
analisador.py — Analisador integrado (léxico + sintático + semântico) da
linguagem MiniLang, gerado com PLY (equivalente a JFlex + JCup em Python).

Uso:
  python analisador.py exemplos/valido_completo.mini
  python analisador.py -c "int x = 1; print(x);"
  python analisador.py arquivo.mini --tokens        # mostra todos os tokens
  python analisador.py arquivo.mini --pilha         # passos do autômato LALR (shift/reduce)
  python analisador.py arquivo.mini --dot arvore.dot  # exporta a árvore para Graphviz
  python analisador.py --exemplos                   # roda todos os arquivos de exemplos/
  python analisador.py --gerar-tabelas              # gera gerado/parser.out (tabelas LALR)

Código de saída: 0 = programa aceito (pode ter avisos); 1 = há erros.
"""

import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import arvore      # noqa: E402
import lexico      # noqa: E402
import semantico   # noqa: E402
import sintatico   # noqa: E402

PASTA = os.path.dirname(os.path.abspath(__file__))
USAR_COR = True


# ------------------------------------------------------------------ terminal
def _cor(t, c):
    return f"\033[{c}m{t}\033[0m" if USAR_COR else t


def verde(t): return _cor(t, "1;32")
def vermelho(t): return _cor(t, "1;31")
def amarelo(t): return _cor(t, "33")
def negrito(t): return _cor(t, "1")
def cinza(t): return _cor(t, "90")


def configurar_terminal(sem_cor):
    global USAR_COR
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if os.name == "nt":
        os.system("")
    USAR_COR = (not sem_cor) and sys.stdout.isatty()


def titulo(t):
    print()
    print(negrito(t))
    print("═" * len(t))


def tabela(cab, linhas):
    linhas = [[str(c) for c in l] for l in linhas]
    larg = [len(h) for h in cab]
    for l in linhas:
        for i, c in enumerate(l):
            larg[i] = max(larg[i], len(c))
    sep = lambda e, m, d: e + m.join("─" * (w + 2) for w in larg) + d
    lin = lambda cs: "│" + "│".join(f" {c:<{w}} " for c, w in zip(cs, larg)) + "│"
    out = [sep("┌", "┬", "┐"), lin(cab), sep("├", "┼", "┤")]
    out += [lin(l) for l in linhas]
    out.append(sep("└", "┴", "┘"))
    return "\n".join("  " + l for l in out)


def fmt_erro(e, codigo_linhas):
    fase, linha, col, msg = e
    cab = f"[{fase}] linha {linha}, coluna {col}: {msg}"
    cab = amarelo(cab) if fase == "aviso" else vermelho(cab)
    trecho = ""
    if 1 <= linha <= len(codigo_linhas):
        trecho = ("\n" + cinza(f"   {linha:>3} │ ") + codigo_linhas[linha - 1]
                  + "\n" + " " * (9 + max(col - 1, 0)) + ("^" if fase != "aviso" else "~"))
    return "  " + cab + trecho


# ----------------------------------------------------------- pilha (LALR)
class _LogPilha:
    """Recebe o log de depuração do PLY e guarda pares (pilha, ação)."""
    def __init__(self):
        self.passos = []
        self._pilha = ""

    @staticmethod
    def _limpa(pilha):
        pilha = re.sub(r"LexToken\((\w+),.*?,\d+,\d+\)", r"\1", pilha)
        pilha = re.sub(r"\$end", "$", pilha)
        return re.sub(r"\. None$", ".", pilha)

    def _registra(self, msg, *args, **kw):
        texto = msg % args if args else msg
        if texto.startswith("Stack"):
            self._pilha = self._limpa(texto.split(":", 1)[1].strip())
        elif texto.startswith("Action"):
            acao = texto.split(":", 1)[1].strip()
            acao = re.sub(r"Shift and goto state (\d+)", r"shift (empilha) → estado \1", acao)
            acao = re.sub(r"Reduce rule \[(.*?)\] with .*? and goto state (\d+)",
                          r"reduce \1 → estado \2", acao)
            acao = acao.replace("<empty>", "ε")
            self.passos.append((self._pilha, acao))
        elif texto.startswith("Done"):
            self.passos.append((self._pilha, "aceita"))

    debug = info = error = warning = critical = _registra


# ------------------------------------------------------------------ análise
def analisar_codigo(codigo, depurar=False):
    log = _LogPilha() if depurar else None
    raiz, err_lex, err_sint = sintatico.analisar(codigo, depurar=log)
    sem = None
    if raiz is not None and not err_lex and not err_sint:
        sem = semantico.analisar(raiz)
    return {"codigo": codigo, "arvore": raiz, "lexicos": err_lex, "sintaticos": err_sint,
            "semantico": sem, "pilha": log}


def aceito(r):
    return (not r["lexicos"] and not r["sintaticos"] and r["semantico"] is not None
            and not r["semantico"].erros)


def executar(codigo, nome="(entrada)", mostrar_tokens=False, pilha=False, dot=None):
    r = analisar_codigo(codigo, depurar=pilha)
    linhas = codigo.split("\n")

    titulo(f"CÓDIGO-FONTE — {nome}")
    for i, l in enumerate(linhas, 1):
        if i == len(linhas) and l == "":
            break
        print(cinza(f"  {i:>3} │ ") + l)

    # ---- léxico
    toks, _ = lexico.tokenizar(codigo)
    titulo("ETAPA 1 — ANÁLISE LÉXICA (gerada pelo ply.lex)")
    if mostrar_tokens:
        print(tabela(["#", "Token", "Lexema", "Lin:Col"],
                     [[i, t.type, t.value if t.type != "LIT_STRING" else f'"{t.value}"',
                       f"{t.lineno}:{t.coluna}"] for i, t in enumerate(toks, 1)]))
    print(f"  {len(toks)} token(s) reconhecido(s); {len(r['lexicos'])} erro(s) léxico(s).")
    for e in r["lexicos"]:
        print(fmt_erro(e, linhas))

    # ---- sintático
    titulo("ETAPA 2 — ANÁLISE SINTÁTICA (parser LALR(1) gerado pelo ply.yacc)")
    if pilha and r["pilha"]:
        print("  Passos do autômato com pilha (LALR):")
        print(tabela(["Passo", "Pilha de símbolos", "Ação"],
                     [[i, p[-70:] if len(p) <= 70 else "…" + p[-69:], a]
                      for i, (p, a) in enumerate(r["pilha"].passos, 1)]))
    if r["sintaticos"]:
        for e in r["sintaticos"]:
            print(fmt_erro(e, linhas))
    if r["arvore"] is not None:
        if r["sintaticos"] or r["lexicos"]:
            print(amarelo("  Árvore parcial (comandos com erro foram descartados na recuperação):"))
        else:
            print(f"  Programa reconhecido. Árvore sintática ({arvore.contar(r['arvore'])} nós):")
        print()
        for l in arvore.imprimir(r["arvore"]).split("\n"):
            print("  " + l)
        if dot:
            with open(dot, "w", encoding="utf-8") as f:
                f.write(arvore.para_dot(r["arvore"], nome))
            print(cinza(f"\n  Árvore exportada para {dot} (use: dot -Tpng {dot} -o arvore.png)"))

    # ---- semântico
    titulo("ETAPA 3 — ANÁLISE SEMÂNTICA")
    sem = r["semantico"]
    if sem is None:
        print(amarelo("  Não executada: corrija primeiro os erros léxicos/sintáticos."))
    else:
        print("  Tabela de símbolos:")
        print(tabela(["Nome", "Tipo", "Escopo", "Nível", "Declarada em", "Inicializada",
                      "Usos", "Atribuições"],
                     [[s.nome, s.tipo, s.escopo, s.nivel, f"{s.linha}:{s.coluna}",
                       "sim" if s.inicializado else "não", s.usos, s.atribuicoes]
                      for s in sem.tabela.todos]) if sem.tabela.todos else "  (vazia)")
        if sem.erros:
            print()
            for e in sem.erros:
                print(fmt_erro(e, linhas))
        if sem.avisos:
            print()
            for e in sem.avisos:
                print(fmt_erro(e, linhas))
        if not sem.erros and not sem.avisos:
            print("  Nenhum erro semântico.")

    # ---- resumo
    titulo("RESULTADO")
    ns = len(sem.erros) if sem else 0
    na = len(sem.avisos) if sem else 0
    print(f"  Erros léxicos: {len(r['lexicos'])} │ sintáticos: {len(r['sintaticos'])} │ "
          f"semânticos: {ns} │ avisos: {na}")
    if aceito(r):
        print(verde("  ✓ PROGRAMA ACEITO") + (" (com avisos)" if na else ""))
    else:
        print(vermelho("  ✗ PROGRAMA REJEITADO"))
    print()
    return r


def rodar_exemplos():
    arquivos = sorted(glob.glob(os.path.join(PASTA, "exemplos", "*.mini")))
    linhas = []
    for arq in arquivos:
        with open(arq, encoding="utf-8") as f:
            r = analisar_codigo(f.read())
        sem = r["semantico"]
        esperado_ok = os.path.basename(arq).startswith("valido")
        linhas.append([os.path.basename(arq), len(r["lexicos"]), len(r["sintaticos"]),
                       len(sem.erros) if sem else "—", len(sem.avisos) if sem else "—",
                       "ACEITO" if aceito(r) else "REJEITADO",
                       "✓" if aceito(r) == esperado_ok else "✗"])
    titulo("BATERIA DE EXEMPLOS")
    print(tabela(["Arquivo", "Léxicos", "Sintáticos", "Semânticos", "Avisos", "Resultado",
                  "Esperado?"], linhas))
    ok = sum(1 for l in linhas if l[-1] == "✓")
    print(f"  {ok}/{len(linhas)} arquivos com o resultado esperado "
          f"(arquivos 'valido_*' devem ser aceitos; 'erro_*' rejeitados).\n")
    return ok == len(linhas)


def main(argv=None):
    p = argparse.ArgumentParser(description="Analisador léxico, sintático e semântico da MiniLang.")
    p.add_argument("arquivo", nargs="?", help="arquivo-fonte .mini")
    p.add_argument("-c", "--codigo", help="código-fonte direto na linha de comando")
    p.add_argument("--tokens", action="store_true", help="lista todos os tokens")
    p.add_argument("--pilha", action="store_true", help="mostra shift/reduce do parser LALR")
    p.add_argument("--dot", metavar="ARQ", help="exporta a árvore sintática em formato DOT")
    p.add_argument("--exemplos", action="store_true", help="roda todos os exemplos")
    p.add_argument("--gerar-tabelas", action="store_true",
                   help="gera gerado/parser.out com os estados e tabelas LALR")
    p.add_argument("--sem-cor", action="store_true", help="desativa cores")
    a = p.parse_args(argv)
    configurar_terminal(a.sem_cor)

    if a.gerar_tabelas:
        caminho = sintatico.gerar_tabelas_lalr(os.path.join(PASTA, "gerado"))
        print(f"Tabelas LALR geradas em {caminho}")
        return 0
    if a.exemplos:
        return 0 if rodar_exemplos() else 1
    if a.codigo is not None:
        codigo, nome = a.codigo, "(linha de comando)"
    elif a.arquivo:
        with open(a.arquivo, encoding="utf-8") as f:
            codigo = f.read()
        nome = os.path.basename(a.arquivo)
    else:
        p.print_help()
        return 0
    r = executar(codigo, nome, a.tokens, a.pilha, a.dot)
    return 0 if aceito(r) else 1


if __name__ == "__main__":
    sys.exit(main())
