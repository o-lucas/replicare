# Layouts e dicionários

Esta pasta concentra a documentação de referência das bases públicas, sem misturar código ou dados brutos na raiz de `data/`.

```text
data/layouts/
├── IBGE/
│   ├── README.md
│   ├── MICRODADOS.md
│   ├── DE_PARA.md
│   ├── layouts e dicionários (XLSX/ODS/PDF)
│   └── agregados/
│       └── dicionários dos agregados
└── TIC/
    ├── README.md
    ├── DE_PARA.md
    └── dicionários ODS
```

- **IBGE:** <https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/>
- **TIC Domicílios 2025:** <https://cetic.br/pt/arquivos/domicilios/2025/individuos/>

Os CSVs brutos ficam em `data/raw/IBGE/` e `data/raw/TIC/`; os Parquet de stage ficam em `data/stage/IBGE/` e `data/stage/TIC/`.

Os dicionários, layouts, PDFs e tabelas de de-para desta pasta são materiais de referência de terceiros (IBGE e Cetic.br/NIC.br). Eles não são relicenciados pela licença do Replicare e permanecem sujeitos aos termos e exigências de atribuição dos produtores originais.
