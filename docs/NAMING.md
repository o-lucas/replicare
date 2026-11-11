# Convenção de nomes

O Replicare usa **português na apresentação** e **inglês na implementação**.

## Regra

- **Código interno:** funções, classes, parâmetros, variáveis, constantes e helpers em inglês.
- **Comentários, docstrings, documentação e textos de UI:** em português.
- **Contrato público:** chaves JSON/API, colunas SQLite, parâmetros de rota/formulário, flags de CLI, IDs de taxonomia e textos persistidos permanecem em português.
- **HTML/CSS:** IDs, classes e textos visíveis continuam em português, porque são apresentação e contrato visual.

## Exemplos

| Camada | Nome |
|---|---|
| Interno Python | `age`, `income`, `education`, `sex`, `filters`, `highlights`, `score_std_global` |
| Interno JavaScript | `filters`, `highlights`, `scoreClass`, `renderHighlights`, `renderTopThree` |
| Contrato público | `idade`, `renda_sm`, `escolaridade`, `sexo`, `filtros`, `destaques`, `agregacao` |
| Taxonomia | `preco_ausente`, `cta_ausente`, `confianca_institucional` |
| SQLite | `simulacoes`, `chamadas_llm`, `renda_sm`, `contexto_oferta` |
| CSS/HTML | `criterios-table`, `criterio-nota`, `destaques`, `top3` |

## Por que essa divisão

Renomear o contrato público quebraria relatórios salvos, a UI atual e a compatibilidade da API. A divisão mantém o código interno consistente sem transformar uma padronização de nomes em uma migração de produto.

Ao criar código novo, use inglês para identificadores internos e português apenas na borda pública, em comentários, documentação e textos exibidos.
