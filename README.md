# Analisador léxico, sintático e semântico — MiniLang

Leo Lobo · Matrícula 2410369 · Trabalho 3 (Analisador sintático e semântico com geradores de código)

**Relatório:** `Relatorio_Analisador_MiniLang_Leo_Lobo_2410369.pdf` (nesta pasta).

Ferramenta geradora: **PLY 3.11** (Python Lex-Yacc), equivalente em Python a JFlex + JCup.
O PLY já está incluído na pasta `ply/`: basta ter **Python 3.8 ou mais novo**, sem instalar nada.

## Arquivos

| Arquivo | Papel |
|---|---|
| `lexico.py` | **Especificação léxica** (papel do `.flex`): tokens e expressões regulares para o `ply.lex` |
| `sintatico.py` | **Especificação sintática** (papel do `.cup`): regras da GLC e ações que montam a árvore, para o `ply.yacc` (LALR(1)) |
| `gramatica.bnf` | A gramática livre de contexto, em BNF |
| `arvore.py` | Nós da árvore sintática, impressão em texto e exportação Graphviz |
| `semantico.py` | Tabela de símbolos (pilha de escopos) e regras semânticas |
| `analisador.py` | Programa principal: integra as 3 etapas |
| `testes.py` | 25 testes automatizados |
| `exemplos/` | Programas válidos (`valido_*`) e com erros (`erro_*`) |
| `saidas/` | Saídas capturadas do terminal |
| `imagens/` | Árvores sintáticas desenhadas (Graphviz) |
| `gerado/parser.out` | Estados e tabelas LALR gerados pelo PLY |
| `ply/` | Biblioteca PLY 3.11 (licença BSD) |

## Como executar

```bash
python analisador.py exemplos/valido_completo.mini        # analisa um arquivo
python analisador.py -c "int x = 1; print(x);"            # analisa um código direto
python analisador.py exemplos/valido_basico.mini --tokens # mostra todos os tokens
python analisador.py -c "int x = 2 * 3;" --pilha          # passos shift/reduce do parser LALR
python analisador.py exemplos/valido_basico.mini --dot arvore.dot   # exporta a árvore (Graphviz)
python analisador.py --exemplos                           # roda todos os exemplos
python analisador.py --gerar-tabelas                      # gera gerado/parser.out
python testes.py                                          # testes automatizados
```

No Windows, use `py` no lugar de `python` se necessário. Código de saída: 0 = aceito, 1 = há erros.
