# Lab05 — Impacto para quem usa o SQLite (#125)

> Gerado por `python -m labs.lab05_sqlite.impacto` a partir dos dados versionados em `labs/lab05_sqlite/data/raw` e da pesquisa documental (`labs/lab05_sqlite/producao.py`). As contas usam a mediana da vazão de escrita de cada ambiente (30 blocos).

## 1. Quem usa qual configuração (pesquisa documental)

Fontes oficiais, acesso em 19/11/2026. A linha do Python foi verificada no ambiente do grupo.

| Quem | Alcance | journal | synchronous | Fonte |
| --- | --- | --- | --- | --- |
| SQLite (padrão da biblioteca) | toda aplicação que não muda a configuração | `DELETE` | FULL | [SQLite — PRAGMA statements](https://www.sqlite.org/pragma.html) |
| Python sqlite3 | scripts e aplicações Python (biblioteca padrão) | `DELETE` | FULL | Verificação local (Python 3.14.7, SQLite 3.50.4) |
| Android SQLiteDatabase (Android 9+) | apps Android que usam a API nativa | `WAL` | não informado | [Android Open Source Project — Compatibility WAL](https://source.android.com/docs/core/perf/compatibility-wal) |
| Android Room (Jetpack) | apps Android que usam a biblioteca recomendada pelo Google | `WAL` | não informado | [Android Developers — RoomDatabase.JournalMode](https://developer.android.com/reference/androidx/room/RoomDatabase.JournalMode) |
| Apple Core Data (iOS 7+ e OS X 10.9+) | apps iOS e macOS que usam Core Data | `WAL` | não informado | [Apple Technical Q&A QA1809](https://developer.apple.com/library/archive/qa/qa1809/_index.html) |
| Firefox (Places: histórico e favoritos) | navegador Firefox | `WAL` | FULL | [Mozilla Bugzilla — Bug 1272025](https://bugzilla.mozilla.org/show_bug.cgi?id=1272025) |

**Leitura:** as duas maiores plataformas móveis **já usam WAL por padrão** (Android 9+ e Room; Apple Core Data desde o iOS 7), e o Firefox usa exatamente `WAL/FULL`, a configuração que o estudo recomenda. Quem fica no padrão `DELETE/FULL` é todo app que abre o SQLite sem configurar nada: apps desktop, servidores pequenos, scripts e qualquer programa Python que use o `sqlite3` da biblioteca padrão.

## 2. O que o padrão custa: velocidade (medido)

Tempo por gravação (uma transação com 1 `INSERT`) em cada ambiente:

| Ambiente | Padrão `DELETE/FULL` | `WAL/FULL` | Economia por gravação | Economia a cada 1 milhão de gravações |
| --- | ---: | ---: | ---: | ---: |
| Notebook · Windows | 6,79 ms | 2,15 ms | 4,64 ms (68%) | 77,3 min |
| Notebook · Linux (WSL2) | 9,86 ms | 5,06 ms | 4,80 ms (49%) | 80,0 min |
| Actions · Ubuntu | 0,65 ms | 0,28 ms | 0,37 ms (57%) | 6,1 min |
| Actions · Windows | 0,78 ms | 0,14 ms | 0,64 ms (82%) | 10,7 min |
| Actions · macOS | 0,63 ms | 0,13 ms | 0,50 ms (79%) | 8,3 min |
| iPhone 11 · iOS | 1,06 ms | 0,14 ms | 0,92 ms (87%) | 15,3 min |

Trocar o padrão por `WAL/FULL` economiza de **0,37 ms a 4,80 ms por gravação**, ou seja, de **49% a 87%** do tempo de cada gravação. No iPhone 11, cada gravação cai de 1,06 ms para 0,14 ms; a cada 1 milhão de gravações, são **15,3 minutos** a menos de espera. No notebook, **77,3 minutos** por milhão.

## 3. O que o padrão custa: tela travada (medido)

| Ambiente | Telas lidas em 3 s (de 600) com escrita em segundo plano: padrão × `WAL/FULL` | Pior leitura no padrão |
| --- | ---: | ---: |
| Notebook · Windows (processos) | 8 × 600 | 3.982 ms |
| iPhone 11 · iOS (threads) | 317 × 600 | 580 ms |

Com uma sincronização gravando em segundo plano, o padrão trava a leitura: um quadro de tela tem 16 ms, e a pior leitura do padrão levou centenas a milhares de milissegundos. Com `WAL/FULL`, todas as 600 telas foram lidas nos dois aparelhos.

## 4. O que o padrão custa: dados perdidos (medido no Linux)

- **Padrão `DELETE/FULL`:** em **20 de 20** quedas de energia simuladas, a última transação que o app já tinha confirmado ao usuário sumiu. Para quem usa o app, é o "salvei e perdi": a última mensagem, a última anotação, o último pedido.
- **`WAL/FULL`:** **0 de 20**. A configuração mais rápida entre as duráveis também foi a que não perdeu nada.
- **`WAL/NORMAL`**, a mais rápida de todas: perdeu dados em **17 de 20** quedas, até **868 transações** de uma vez. Só serve para dados que podem ser refeitos (cache, rascunho, telemetria).

## 5. Ordem de grandeza (cenário, não medição)

| Número | O que é | Fonte | Data do número | Acesso |
| ---: | --- | --- | --- | --- |
| mais de 1 trilhão | arquivos de banco SQLite em uso (estimativa do fornecedor) | [SQLite — Most Widely Deployed](https://www.sqlite.org/mostdeployed.html) | — | 26/11/2026 |
| 3 bilhões | dispositivos Android ativos por mês | [Google I/O 2022](https://blog.google/products-and-platforms/platforms/android/io22-multideviceworld/) | 11/05/2022 | 26/11/2026 |
| 2,5 bilhões | dispositivos Apple ativos na base instalada | [Apple — resultados do 1º trimestre fiscal de 2026](https://www.apple.com/newsroom/2026/01/apple-reports-first-quarter-results/) | 29/01/2026 | 26/11/2026 |

**A conta.** Se cada um dos 2,5 bilhões de dispositivos Apple fizesse **uma única gravação por dia** no padrão em vez de `WAL/FULL`, com a economia medida no iPhone 11 (0,92 ms):

> 0,92 ms × 2,5 bilhões × 1 por dia ÷ 3.600 s = **639 horas de espera por dia**, somadas entre todos os aparelhos.

Com os 3 bilhões de Android, supondo a mesma economia por gravação do iPhone 11, seriam **767 horas por dia**. Um app real grava muito mais que uma vez por dia, então esse número cresce na mesma proporção. **É exatamente o custo que o Google e a Apple evitaram ao adotar o WAL como padrão**, e é o custo que continua recaindo em quem usa o SQLite sem configurar.

## 6. O que não é possível afirmar

- **Não** afirmamos quantas horas o mundo economiza: o cenário usa uma gravação por aparelho por dia como parâmetro explícito, e nem todo aparelho é um iPhone 11 nem todo app usa o SQLite do mesmo jeito.
- **Não** somamos aparelhos Apple e Android nem tratamos esses números como usuários do SQLite: são bases diferentes, em datas diferentes (seção 1.2 da proposta).
- **Não** medimos apps reais em produção, só cargas sintéticas que imitam o padrão de um app (transações pequenas, um escritor).
- **Não** medimos o Android: não conseguimos um aparelho para a coleta. Para ele, contamos só com a documentação oficial (WAL por padrão) e com a direção dos efeitos, que se repetiu nos 6 ambientes medidos.
- A perda de dados foi medida **só no Linux** (ext4). No iPhone e no macOS, o `FULL` não força a gravação física por padrão (`fullfsync`), então o comportamento numa queda pode ser diferente.
- A plataforma não informa o `synchronous` que usa (Android e Apple: "não informado"), então não dá para dizer se esses aparelhos estão em `WAL/FULL` ou em `WAL/NORMAL`.
