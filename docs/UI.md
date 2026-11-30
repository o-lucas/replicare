# UI do MVP

HTML, CSS e JavaScript sem build, servidos pela FastAPI em `/`. A UI conversa
com a API por `fetch` e não tem estado próprio além do formulário.

## Fluxo

1. **Arte e público:** upload da imagem, texto do post e contexto da oferta
   (opcionais), filtros de renda, idade, escolaridade e sexo.
2. **UF/região:** seleção por regiões e estados, com mapa do Brasil sincronizado.
3. **Resumo lateral:** acompanha o preenchimento e lista os estados escolhidos.
4. **Processamento:** tapume com grafo de etapas alimentado pelo `progresso` da
   API (arte → território → amostra → leitura → síntese).
5. **Relatório:** leitura por pilar, objeções, Plano Prático e base da análise.

## Páginas

- `/` — formulário (`index.html` + `app.js`).
- `/relatorio/{id}` — relatório autocontido; o ID vem de `location.pathname`
  (aceita também `?id=`).
- `/?repetir={id}` — formulário preenchido a partir de uma análise anterior.

## Provedor

O padrão é `deepseek` / `deepseek-flash`. Para demonstrar o fluxo sem chave:

```bash
LLM_PROVIDER=fake
```

O banner de demonstração aparece quando `/health` informa `llm_provider=fake`.
O provedor fake não avalia a imagem; serve apenas para demonstrar o fluxo.

## Regras de copy

- O card principal é **“Diagnóstico geral”** e mostra a contagem de ajustes, não
  a nota numérica.
- Nenhum número de nota nem faixa aparece na tela; o número fica no JSON e no
  SQLite. Garantido por `tests/test_copy.py`.
- “Forte” não promete resultado: vale a frase fixa de diagnóstico da arte
  estática.
- Termos afirmativos como “previsão”, “aprovação do público” e “taxa de
  conversão” são proibidos.

## Fora do escopo

- autenticação por usuário;
- build/framework no frontend;
- upload de vídeo ou carrossel;
- uso público sem revisão da validação.
