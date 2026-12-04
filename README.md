# Laboratorio de Experimentacao de Software

[![testes](https://github.com/JoaoRajao/lab-medicao/actions/workflows/testes.yml/badge.svg)](https://github.com/JoaoRajao/lab-medicao/actions/workflows/testes.yml)

Repositorio do grupo para os laboratorios da disciplina, com um pipeline analitico compartilhado
(Python + DuckDB + dbt) e um lab por pasta em `labs/`.

## Estrutura

```text
shared/                  # infra reaproveitavel entre labs (nao sabe o tema de nenhum lab)
  github_client.py        # transporte GraphQL puro (auth, retry, rate limit)
  github_rest.py           # transporte REST com cache em disco, retomada, rate limit e backoff
  pagination.py            # paginador generico por cursor
  warehouse.py              # leitura/escrita generica no DuckDB compartilhado
  checkpoint.py              # checkpoint JSONL generico para coletas longas
  kanban/
    export_project_snapshot.py  # roda toda sprint, de qualquer lab
  viz/
    charts.py                    # motor de grafico generico (paleta, mark specs)

data/
  warehouse.duckdb          # unico DuckDB do semestre (gitignored, regenerado a partir dos parquets)
  kanban_snapshots/         # CSVs de fechamento de sprint do GitHub Projects (semestre inteiro)

labs/
  lab01_repos_populares/    # Lab01: mineracao de repositorios populares do GitHub
    ingest.py                 # UNICO arquivo especifico: query GraphQL + schema + mapeamento
    visualize.py               # graficos especificos do Lab01
    config/, data/
  lab03_dora/               # Lab03: mineracao de metricas DORA (python -m labs.lab03_dora)

airflow/                 # DAGs, imagem e profile dbt da orquestracao diaria do Lab02
docker-compose.yml       # Airflow local com PostgreSQL e LocalExecutor

models/
  staging/lab01/   gold/lab01/     # modelos dbt do Lab01 (um subdiretorio por lab)
tests/lab01/                        # testes de consistencia do Lab01
tests/lab03/                        # testes pytest do Lab03 (rodam no CI)
.github/workflows/testes.yml        # CI: testes e cobertura do Lab03 a cada push
docs/lab01/                         # relatorios do Lab01
```

Cada lab novo segue o mesmo padrao: uma pasta em `labs/`, um subdiretorio homonimo em
`models/staging/`, `models/gold/`, `tests/` e `docs/`. Nenhum lab precisa alterar `shared/`.

## Labs

| Lab | Tema | Documentacao |
| --- | --- | --- |
| Lab01 | Mineracao de repositorios populares do GitHub (RQ01-RQ07) | [`labs/lab01_repos_populares/README.md`](labs/lab01_repos_populares/README.md), relatorios em [`docs/lab01/`](docs/lab01/) |
| Lab02 | Assistentes de IA vs. codificacao manual, experimento controlado (RQ1-RQ3) | [`labs/lab02_ia_vs_manual/README.md`](labs/lab02_ia_vs_manual/README.md), relatorios em [`docs/lab02/`](docs/lab02/) |
| Lab03 | Mineracao de metricas DORA em repositorios open-source (RQ01-RQ08) | [`labs/lab03_dora/README.md`](labs/lab03_dora/README.md) |
| Lab04 | Testes de hipotese para taxa de falha de CI (P4) | [`labs/lab04_ci/README.md`](labs/lab04_ci/README.md) |
| Lab05 | SQLite em producao: journal (WAL x DELETE), sincronizacao, durabilidade e concorrencia | [`docs/lab05/relatorio_final.md`](docs/lab05/relatorio_final.md), [dashboard publicado](https://joaorajao-lab-medicao-labslab04-ciapp-jw2ure.streamlit.app/lab05) |

## Como criar um lab novo

`shared/` nao sabe o tema de nenhum lab -- so transporte HTTP, paginacao, warehouse e graficos.
Um lab novo, mesmo com fonte de dados/tema totalmente diferente do Lab01, **nao precisa alterar
nada em `shared/`**:

```mermaid
flowchart LR
    subgraph shared["shared/ (nao muda por lab)"]
        GC["github_client.py<br/>execute() + load_env_file()"]
        PG["pagination.py<br/>paginate()"]
        WH["warehouse.py<br/>create_and_load_table()<br/>export_table() / read_table()"]
        CK["checkpoint.py<br/>load_checkpoint()<br/>append_checkpoint()"]
        VZ["viz/charts.py<br/>fetch_distribution()<br/>plot_distribution()"]
    end

    L1["labs/lab01_repos_populares/<br/>ingest.py + visualize.py"] --> shared
    L2["labs/lab02_&lt;tema&gt;/<br/>ingest.py + visualize.py"] --> shared

    shared --> DB[("data/warehouse.duckdb<br/>compartilhado")]
```

Checklist para `labs/lab02_<tema>/`:

1. **`labs/lab02_<tema>/ingest.py`** -- o unico arquivo obrigatorio. Define a(s) query(ies)
   GraphQL, o schema de colunas (`list[tuple[nome, tipo_sql]]`) e `build_record()` (JSON da API ->
   linha). Usa `shared.github_client`, `shared.pagination.paginate()` e
   `shared.warehouse.create_and_load_table()`/`export_table()` para o resto. Esqueleto minimo:

   ```python
   from shared.github_client import GitHubGraphQLClient, load_env_file
   from shared.pagination import paginate
   from shared.warehouse import create_and_load_table, export_table

   QUERY = """
   query MinhaQuery($first: Int!, $after: String) {
     minhaColecao(first: $first, after: $after) {
       pageInfo { hasNextPage endCursor }
       nodes { id algumCampo }
     }
   }
   """
   TABLE_NAME = "lab02_algum_tema"
   COLUMNS = [("id", "bigint"), ("campo_x", "varchar")]

   def build_record(node: dict) -> dict:
       return {"id": node["id"], "campo_x": node["algumCampo"]}

   def main() -> None:
       load_env_file(REPO_ROOT_ENV_PATH)
       client = GitHubGraphQLClient(token=...)
       nodes = paginate(client, QUERY, {}, path="minhaColecao", page_size=50)
       records = [build_record(n) for n in nodes]
       create_and_load_table(TABLE_NAME, COLUMNS, records)
       export_table(TABLE_NAME, parquet_path=..., csv_path=...)
   ```

2. **`labs/lab02_<tema>/visualize.py`** (se for gerar graficos) -- so as faixas/agrupamentos do
   tema nas suas proprias queries SQL, chamando `shared.viz.charts.fetch_distribution()` e
   `plot_distribution()` pra desenhar (mesma paleta e estilo do Lab01, de graca).
3. **`models/staging/lab02/`** e **`models/gold/lab02/`** -- os modelos dbt, lendo da tabela
   criada pelo `ingest.py` (`{{ source(...) }}`/`from lab02_algum_tema`).
4. **`tests/lab02/`** -- testes de consistencia (opcional, mas recomendado).
5. **`docs/lab02/`** -- relatorios.

O Kanban (`shared/kanban/export_project_snapshot.py`) ja funciona pro lab novo automaticamente --
o board e do semestre inteiro, nao por lab, entao nao ha nada a configurar ali.

## Ambiente Python (unico para o repositorio inteiro)

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Isso instala `dbt-duckdb`, `duckdb`, `matplotlib` e `certifi` -- tudo que qualquer lab ou o dbt
precisam. Nao ha ambiente virtual por pasta.

## Airflow

O Lab02 possui duas DAGs: uma ingestao diaria as 03:00 (`America/Sao_Paulo`) e uma transformacao
dbt disparada quando o Parquet dos trials e atualizado. O ambiente completo sobe com:

```bash
docker compose build
docker compose up airflow-init
docker compose up -d
```

A interface fica em <http://localhost:8080>, com credenciais locais `airflow` / `airflow`. A
configuracao operacional esta no
[`README do Lab02`](labs/lab02_ia_vs_manual/README.md#orquestracao-diaria-com-airflow), e o diagrama
completo esta em [`docs/lab02/airflow_architecture.md`](docs/lab02/airflow_architecture.md).

## dbt

Copie o profile de exemplo (aponta para o warehouse compartilhado `data/warehouse.duckdb`):

```bash
mkdir -p ~/.dbt
cp profiles.example.yml ~/.dbt/profiles.yml
```

Rodar todos os modelos e testes do Lab01:

```bash
dbt run --select staging.lab01 gold.lab01
dbt test --select staging.lab01 gold.lab01
```

## Dashboard Streamlit

O dashboard abre por padrao no Lab03, lendo `labs/lab03_dora/data/dataset.csv` diretamente.
Os Labs 01 e 02 continuam consultando snapshots Parquet das tabelas gold; a DAG do Lab02 publica
seus arquivos automaticamente depois de `dbt test`. Com o Compose, a interface sobe em
<http://localhost:8501>. Para rodar sem Docker ou atualizar manualmente:

```bash
python -m shared.publish_gold --lab lab02
streamlit run dashboard/app.py
```

Para incluir o Lab01, materialize e teste seus modelos e publique os resultados:

```bash
dbt run --select staging.lab01 gold.lab01
dbt test --select staging.lab01 gold.lab01
python -m shared.publish_gold --lab lab01
```

Os snapshots em `data/published/` sao locais e regeneraveis. O diagrama editavel do fluxo esta em
[`docs/lab02/lab02_pipeline_architecture.excalidraw`](docs/lab02/lab02_pipeline_architecture.excalidraw).

## GitHub Token (`.env` na raiz)

Tanto a ingestao de cada lab quanto o snapshot do Kanban usam o mesmo `GITHUB_TOKEN`, lido de um
`.env` **na raiz do repositorio** (nunca commitado):

```env
GITHUB_TOKEN=github_pat_seu_token_aqui
```

O token de ingestao (`labs/*/ingest.py`) precisa de acesso de leitura ao GitHub normal. O de
snapshot do Kanban (`shared/kanban/export_project_snapshot.py`) precisa do escopo `read:project`
(PAT classico) ou da permissao "Projects: Read" (fine-grained).

## Snapshot de fechamento de sprint (Kanban)

O GitHub Projects (v2) nao guarda historico de mudanca de coluna consultavel via API. Por isso, ao
final de cada sprint, qualquer lab pode rodar (a partir da raiz do repositorio):

```bash
python -m shared.kanban.export_project_snapshot --sprint Lab01S01
```

Gera `data/kanban_snapshots/snapshot_<sprint>_<data>.csv`. Esses CSVs sao versionados -- formam a
serie historica que serve de base para os labs de analise de processo.

## Dados que nao sobem para o Git

- `.env` (raiz)
- `.venv/`
- `data/*.duckdb` (warehouse, regenerado a partir dos parquets versionados)
- `labs/*/data/checkpoints/*.jsonl`
- `target/`, `logs/`

Os parquets/CSVs finais de cada lab (ex.: `labs/lab01_repos_populares/data/parquet/repositories.parquet`)
sobem para o repositorio para facilitar a avaliacao sem reprocessar a API.
