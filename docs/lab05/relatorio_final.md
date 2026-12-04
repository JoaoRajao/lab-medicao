# SQLite: qual configuração usar? — Relatório final do Lab05

**Laboratório de Experimentação de Software · Lab05 · Engenharia de Software, 6º período (noite) · Prof. Danilo Maia**

**Grupo:** Pedro Moreira Ramos, Otávio Salomão Ferreira e João Vitor Pedersoli Rajão

**Repositório:** <https://github.com/JoaoRajao/lab-medicao> · **GitHub Projects:** <https://github.com/users/JoaoRajao/projects/4> · **Dashboard:** <https://joaorajao-lab-medicao-labslab04-ciapp-jw2ure.streamlit.app/lab05> (ou localmente: `streamlit run labs/lab05_sqlite/app.py`)

> **Formato escolhido (seção 8):** este relatório em Markdown, versionado ao lado do código e dos dados, mais um **dashboard interativo** (Streamlit) que mostra a resposta primeiro e traz uma calculadora para o leitor decidir a configuração do próprio app. A **apresentação** é uma **reunião simulada com o CTO** de uma empresa que mantém um app, com demonstração ao vivo do dashboard ([roteiro](apresentacao.md)). Todos os números deste texto vêm dos dados versionados, por meio dos documentos gerados por script: [`resultados.md`](resultados.md), [`robustez.md`](robustez.md) e [`impacto.md`](impacto.md).

---

## Resumo

O SQLite é o banco de dados embutido em celulares, navegadores, sistemas operacionais e no Python. Seu fornecedor estima mais de 1 trilhão de bancos em uso. Duas configurações decidem como ele grava: o modo de *journal* (`DELETE`, o padrão, ou `WAL`) e o nível de sincronização com o disco (`FULL`, o padrão, ou `NORMAL`). Medimos o efeito dessas configurações em desempenho, durabilidade e concorrência, com experimentos controlados em blocos aleatorizados, 250 falhas provocadas e replicação em 6 ambientes, incluindo um iPhone 11.

**O que o estudo mostrou:** trocar o padrão `DELETE/FULL` por **`WAL/FULL`** fez as gravações ficarem **3,16× mais rápidas** no ambiente principal, eliminou o bloqueio da leitura enquanto o app grava (**600 de 600** telas lidas, contra **8**) e **não perdeu nenhuma transação** em 20 quedas de energia simuladas. O padrão, ao contrário, perdeu a última transação confirmada em **20 de 20** quedas. O `NORMAL` acelera o WAL em até **442×**, mas perdeu dados em **17 de 20** quedas. A direção dos efeitos se repetiu em **29 de 30** comparações nos 6 ambientes.

**O que isso significa para quem usa o SQLite:** Android e Apple já usam WAL por padrão; quem fica exposto é todo app que usa o SQLite sem configurar, inclusive qualquer programa em Python. Para eles, a recomendação é uma linha de código: `PRAGMA journal_mode=WAL`.

---

## 1. O software: real, em operação e de alto impacto

| Critério | Evidência | Fonte (acesso em 26/11/2026) |
| --- | --- | --- |
| **Real** | Biblioteca de banco de dados com código em domínio público, documentação oficial e repositório mantido pelo fornecedor (Fossil). | [sqlite.org](https://www.sqlite.org/) · [Documentação](https://www.sqlite.org/docs.html) · [Domínio público](https://www.sqlite.org/copyright.html) |
| **Em operação** | Versão mais recente da linha 3.54: **3.54.1**, de 16/10/2026; correções 3.53.6, 3.50.8 e 3.44.7 publicadas em 13/11/2026. Embutido no Android (`android.database.sqlite`), no Core Data da Apple, no Chrome, no Firefox e no Windows. | [Histórico de versões](https://www.sqlite.org/chronology.html) · [Android](https://developer.android.com/reference/android/database/sqlite/package-summary) · [Core Data](https://developer.apple.com/documentation/coredata/nspersistentstore/storetype/sqlite) · [Usuários](https://www.sqlite.org/famous.html) |
| **Alto impacto** | Mais de **1 trilhão de bancos SQLite em uso** (estimativa do fornecedor). Mais de **3 bilhões** de Android ativos (Google, 11/05/2022) e **2,5 bilhões** de dispositivos Apple ativos (Apple, 29/01/2026). | [Most Widely Deployed](https://www.sqlite.org/mostdeployed.html) · [Google I/O 2022](https://blog.google/products-and-platforms/platforms/android/io22-multideviceworld/) · [Apple](https://www.apple.com/newsroom/2026/01/apple-reports-first-quarter-results/) |

**Não é mineração de repositório.** O objeto de estudo é o SQLite em funcionamento, rodando nas versões que vêm de fábrica em cada ambiente (3.50.4 no Python 3.14, 3.46.1 no Ubuntu, 3.43.2 no iOS 18). O código-fonte e o repositório não foram analisados; servem só como evidência de que o software existe. É o caso previsto no FAQ do enunciado ("rodar no ambiente do grupo um software open source usado em produção continua valendo").

Candidatos descartados: PostgreSQL 15 × 17 (exemplo do próprio enunciado, provável escolha de outro grupo) e incidentes em páginas de status (amostra pequena pela API pública). Detalhes na [proposta](proposta.md#1-software-e-evidências-dos-três-critérios-117).

## 2. Pergunta de pesquisa e caminho

> **Quanto as configurações de journal (`WAL` × `DELETE`) e de sincronização (`FULL` × `NORMAL`) do SQLite mudam a vazão e a latência de escrita e de leitura, e o que se perde em durabilidade em troca?**

**Caminhos combinados (seção 2b):**

1. **Rodar o software no ambiente do grupo:** experimentos controlados com as configurações de produção, sob a mesma carga, em 6 ambientes.
2. **Pesquisa documental:** a configuração que Android, Apple, Firefox e Python usam em produção, só em fontes oficiais ([`producao.py`](../../labs/lab05_sqlite/producao.py)). Liga o resultado do laboratório a quem usa o SQLite de fato.

**Por que essa pergunta:** a própria documentação descreve um *trade-off* mensurável. O WAL "é significativamente mais rápido na maioria dos cenários", e no WAL o `NORMAL` faz "as transações deixarem de ser duráveis" numa queda de energia ([wal.html](https://www.sqlite.org/wal.html)). Quem decide é quem desenvolve o app, então o resultado vira uma recomendação direta.

**GQM.** *Analisar* o SQLite com diferentes `journal_mode` e `synchronous`, *com o propósito de* avaliar, *com respeito a* desempenho (vazão e latência) e durabilidade, *do ponto de vista de* quem desenvolve aplicações que embutem o SQLite, *no contexto de* cargas sintéticas de transações pequenas em computadores e celulares.

| Pergunta | Métricas |
| --- | --- |
| Q1. O WAL aumenta a vazão de escrita? | M1 transações/s · M2 latência mediana · M3 p95 |
| Q2. O WAL muda o desempenho de leitura? | M4 consultas/s · M5 latência mediana |
| Q3. Quanto o `NORMAL` acelera, e o que custa em durabilidade? | M1, M3 · M6 transações confirmadas perdidas após falha |
| Q4. Quão estável é cada configuração? | M7 coeficiente de variação entre blocos |
| Q5. Qual configuração o SQLite usa em produção? | M8 configuração documentada por plataforma (nominal) |
| Q6. Leitura e escrita ao mesmo tempo se bloqueiam? *(acrescentada na S03)* | M9 telas lidas em 3 s · M10 latência p99 da leitura · M11 transações/s do escritor |

## 3. Classificação da pesquisa (7 categorias, versão final)

| Categoria | Classificação | Justificativa |
| --- | --- | --- |
| **Natureza** | Aplicada | Responde a uma decisão prática (que configuração usar), tomada por quem desenvolve apps, navegadores e sistemas. O produto final é uma recomendação e uma calculadora, não uma teoria. |
| **Objetivos** | Explicativa (com parte descritiva) | Manipulamos a configuração para estabelecer causa e efeito sobre desempenho, perda de dados e bloqueio. A magnitude é descrita com mediana, IQR e razão das medianas. A pesquisa documental (Q5) é descritiva. |
| **Abordagem** | Quantitativa | Vazão e latência em escala de razão; transações perdidas e telas lidas como contagens; configuração de produção como variável nominal. Não há dado qualitativo. |
| **Procedimentos** | Experimental + documental | Três experimentos controlados (desempenho em fatorial 2 × 2; durabilidade com falhas provocadas; concorrência com hipóteses pré-registradas), replicados em 6 ambientes, mais a pesquisa documental em fontes oficiais. |
| **Tempo** | Transversal | Todas as medições entre 19/11 e 27/11/2026 (horário UTC dos `*_ambiente.json`), com a versão do SQLite que cada ambiente traz. Não acompanhamos a evolução entre versões. |
| **Controle** | Experimento controlado em laboratório | O grupo controla o ambiente, os fatores e a carga; sorteia a ordem dos tratamentos em blocos (semente 42); cria banco novo a cada medição; provoca as falhas de forma controlada e confere que cada queda de fato reiniciou o sistema. |
| **Nível de evidência** | Alto para validade interna e para a direção; moderado para validade externa | O desenho aleatorizado e pareado sustenta a causalidade em cada ambiente, e a direção se repetiu em 29 de 30 pares. A magnitude muda entre ambientes, a queda de energia só foi simulada no Linux, a carga é sintética e não houve Android ([ameaças, seção 5](ameacas_validade.md#5-ligação-com-o-nível-de-evidência-7-categorias)). |

**O que mudou desde a S01:** *Procedimentos* passou de "experimental + documental" com um experimento para três experimentos e replicação; *Nível de evidência* passou de "limitado para validade externa" a "moderado", porque a replicação em 6 ambientes (incluindo um celular real) e a durabilidade medida reduziram as duas maiores ameaças da primeira versão (uma máquina só e durabilidade só pela documentação).

## 4. Método

### 4.1 Hipóteses e variáveis

| Hipótese | H₀ | H₁ | Teste |
| --- | --- | --- | --- |
| **H-1** Escrita × journal (`FULL`) | vazão do WAL ≤ DELETE | WAL > DELETE | Wilcoxon pareado unicaudal, Holm |
| **H-2** Leitura avulsa × journal | WAL = DELETE | WAL ≠ DELETE | Wilcoxon pareado bicaudal, Holm |
| **H-3** Escrita × synchronous (WAL) | NORMAL ≤ FULL | NORMAL > FULL | Wilcoxon pareado unicaudal, Holm |
| *E-1* (exploratória) Leitura em 1 transação | WAL = DELETE | WAL ≠ DELETE | Wilcoxon pareado bicaudal |
| *E-2* (exploratória) Escrita × synchronous (DELETE) | NORMAL ≤ FULL | NORMAL > FULL | Wilcoxon pareado unicaudal |
| **D-1** Durabilidade do NORMAL | WAL/NORMAL perde tanto quanto WAL/FULL | perde mais | Fisher exato unicaudal, Holm |
| **D-2** Correção EXTRA | DELETE/FULL perde tanto quanto DELETE/EXTRA | perde mais | Fisher exato unicaudal, Holm |
| **C-1** Leitura com escrita em andamento | p99 da leitura no DELETE ≤ WAL | DELETE > WAL | Wilcoxon pareado unicaudal, Holm |
| **C-2** Escrita com leituras em andamento | vazão do escritor no WAL ≤ DELETE | WAL > DELETE | Wilcoxon pareado unicaudal, Holm |

- **Independentes:** `journal_mode` ∈ {DELETE, WAL}, `synchronous` ∈ {FULL, NORMAL} (mais `DELETE/EXTRA` na durabilidade).
- **Controladas:** versão do SQLite e do Python em cada ambiente, registro de 200 bytes, tamanho de cada carga, banco novo por medição, semente.
- **Objetos:** arquivos de banco criados pelos scripts. Não há participantes humanos.

### 4.2 Desenho e instrumentação

| Experimento | Desenho | Script | Dados |
| --- | --- | --- | --- |
| Desempenho | Fatorial 2 × 2 em 30 blocos completos aleatorizados; 3 cargas (500 escritas de 1 `INSERT` por transação; 5.000 leituras avulsas por chave; 5.000 leituras numa transação) | [`coleta.py`](../../labs/lab05_sqlite/coleta.py) | `coleta_*.csv` (6 ambientes) |
| Durabilidade | 5 configurações × (30 encerramentos forçados do processo no Windows + 20 quedas do sistema no Linux com `echo b > /proc/sysrq-trigger`); escritor em passo único com o controlador, contando transações já confirmadas que sumiram | [`durabilidade.py`](../../labs/lab05_sqlite/durabilidade.py) | `durabilidade.csv` (250 falhas) |
| Concorrência | 30 blocos; 4 configurações com e sem escritor em segundo plano; leitor de telas de 50 linhas a cada 5 ms por 3 s; *timeout* padrão do Python (5 s) | [`concorrencia.py`](../../labs/lab05_sqlite/concorrencia.py) | `concorrencia*.csv` (notebook e iPhone) |
| Replicação | A coleta de desempenho repetida com o mesmo script e semente | [`.github/workflows/lab05-replicacao.yml`](../../.github/workflows/lab05-replicacao.yml), [`coleta_celular.md`](coleta_celular.md) | Notebook Windows e Linux (WSL2), Actions Ubuntu/Windows/macOS, iPhone 11 |

Cada medição confere se a configuração foi de fato aplicada (o SQLite ignora `PRAGMA` inválido sem avisar). O ambiente de cada coleta (versões, sistema, processador, disco) fica num `*_ambiente.json` ao lado dos dados. Um piloto de 5 blocos (S01) testou o script e revelou a questão da leitura em *autocommit*, que levou à carga E-1.

### 4.3 Análise

- **Descritiva:** mediana, IQR, extremos e coeficiente de variação, em escala log (as vazões variam em ordens de grandeza).
- **Testes:** Wilcoxon pareado por bloco (não paramétrico, porque há assimetria e atípicos), com Holm em cada família confirmatória e teste t pareado como sensibilidade. Contagens de perda: Fisher exato, com IC de Clopper-Pearson.
- **Tamanho do efeito:** razão das medianas com IC 95% por *bootstrap* pareado (10.000 reamostragens) e correlação rank-bisserial.
- **Poder:** simulação de erro tipo I e poder com n = 30 (a partir do piloto e, para efeitos pequenos, da própria coleta).
- **Atípicos:** regra 3 × IQR definida antes da análise; reportados e mantidos.

### 4.4 Ética

Tudo roda em máquinas do grupo (notebook, máquinas do GitHub Actions do próprio repositório e o iPhone de um integrante). Nenhum sistema de terceiros recebe carga, nenhum dado pessoal é coletado (os dados gravados são texto aleatório) e não há participantes. O `*_ambiente.json` guarda só versões, sistema e processador.

## 5. Conceitos da disciplina teórica aplicados

| Conceito | Onde aparece no estudo |
| --- | --- |
| **GQM** (template de Basili) | Objetivo, 6 perguntas e 11 métricas (seção 2). |
| **Entidades e atributos** | Entidade: produto (SQLite em execução). Atributos externos: comportamento temporal, capacidade, tolerância a falhas. Medidas diretas (duração, transações perdidas) e derivadas (vazão = operações ÷ duração; percentis; razão das medianas). |
| **Escalas** | Vazão e latência em escala de razão: permitem dizer "3,16× mais rápido". Perda de dados por rodada: contagem; proporção de rodadas com perda com IC exato. Configuração: nominal (frequências). Por isso nada de média em M8, e razões só onde a escala permite ([proposta, 2.3](proposta.md#23-métricas-entidade-atributo-e-escala)). |
| **ISO/IEC 25010** | *Eficiência de desempenho* (comportamento temporal: latência; capacidade: vazão) e *confiabilidade* (tolerância a falhas: perda de transações; recuperabilidade: `integrity_check` em 250 de 250 bancos após a falha). |
| **Goodhart, Campbell, McNamara** | Se a meta fosse só "transações por segundo", a resposta seria `NORMAL` (442× mais rápido no Linux) e o app perderia até 868 transações numa queda. A durabilidade medida é a contramétrica, e o dashboard nunca mostra ganho sem custo. McNamara: o que não medimos (Android, apps reais) está declarado em vez de ignorado. |
| **Planejamento de experimentos** | Hipóteses com H₀/H₁ e cauda definidas antes; variáveis independentes, dependentes e controladas; blocos completos aleatorizados; instrumentação conferida por testes automatizados; piloto. |
| **Ameaças à validade** | Os 4 tipos, com mitigação e situação ([ameacas_validade.md](ameacas_validade.md)). |
| **Análise** | Descritiva robusta, teste adequado ao desenho pareado e à escala, tamanho do efeito com IC, correção para múltiplas comparações, poder. |
| **Categorias de pesquisa** | As 7 categorias com justificativa (seção 3). |
| Não usados | **DORA, MTBF/MTTR, SLI/SLO** medem a operação de um serviço ao longo do tempo; uma biblioteca embutida não tem implantações nem incidentes próprios. **LOC, CK, Halstead** medem código-fonte, que o enunciado exclui. |

## 6. O que veio dos laboratórios anteriores

| Lab | Reaproveitado | Como |
| --- | --- | --- |
| Lab01 | Coleta automatizada por script; Kanban no GitHub Projects | Toda coleta é um script com CSV versionado; snapshots de sprint com `shared/kanban/export_project_snapshot.py`, o mesmo do Lab01. |
| Lab02 | Desenho de experimento com tratamentos, contrabalanceamento e piloto; Wilcoxon pareado | O contrabalanceamento do crossover virou blocos completos com ordem sorteada; o piloto da S01 mudou o desenho (carga E-1), como no Lab02. |
| Lab03 | Ideia de medir falhas e recuperação (métricas DORA) | Não as métricas em si (ver seção 5), mas a pergunta "o que acontece quando falha e o sistema se recupera?" virou o experimento de durabilidade. |
| Lab04 | Escolha do teste pela escala e pelo desenho; simulação de erro tipo I e poder; intervalos de proporção; dashboard; testes automatizados | Simulação de poder com n = 30; IC de Clopper-Pearson para as perdas; dashboard Streamlit; `pytest` cobrindo coleta, dados, análise, robustez e painel. |
| **Feito do zero** | — | Teste de durabilidade com queda real do sistema; teste de concorrência com hipóteses pré-registradas; replicação em 6 ambientes (CI multiplataforma e celular); pesquisa documental; calculadora de configuração. |

## 7. Resultados

### 7.1 Desempenho (ambiente principal: notebook Windows, 30 blocos)

| Comparação | Razão das medianas (IC 95%) | p (Holm) | Conclusão |
| --- | ---: | ---: | --- |
| **H-1** Escrita: WAL × DELETE (`FULL`) | **3,16×** [3,11; 3,29] | 2,79 × 10⁻⁹ | WAL grava 3,16× mais rápido |
| **H-2** Leitura avulsa: WAL × DELETE | **5,31×** [5,20; 5,36] | 2,79 × 10⁻⁹ | WAL lê 5,31× mais rápido em consultas avulsas |
| **H-3** Escrita no WAL: NORMAL × FULL | **168,30×** [160,83; 172,38] | 2,79 × 10⁻⁹ | NORMAL acelera o WAL em 168× |
| *E-1* Leitura em 1 transação: WAL × DELETE | 0,99× [0,97; 1,02] | p = 0,626 | Sem diferença detectável |
| *E-2* Escrita no DELETE: NORMAL × FULL | 1,46× [1,44; 1,50] | p < 0,001 | NORMAL acelera pouco o DELETE |

- **Interação:** o `NORMAL` acelera o DELETE só 1,46×, mas o WAL 168×, porque no WAL ele deixa de sincronizar o disco a cada *commit*.
- **Leitura (H-2 × E-1):** a vantagem do WAL na leitura avulsa vem do custo de abrir cada transação (travar e destravar o arquivo no DELETE). Com todas as leituras numa só transação, a diferença some. O resultado é compatível com os "1–2% mais lento" da documentação, mas 30 blocos têm poder de só 58% para detectar 2% (100% para 5%), então não afirmamos que são iguais.
- Rank-bisserial = 1,00 em H-1 a H-3; o teste t pareado coincidiu em todas as conclusões; 0 atípicos na vazão. Detalhes e gráficos em [`resultados.md`](resultados.md).

### 7.2 Durabilidade (250 falhas provocadas)

| Falha | `DELETE/FULL` (padrão) | `DELETE/NORMAL` | `DELETE/EXTRA` | `WAL/FULL` | `WAL/NORMAL` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Processo encerrado à força (Windows) | 0 de 30 | 0 de 30 | 0 de 30 | 0 de 30 | 0 de 30 |
| Queda do sistema (Linux) | **20 de 20** (1 transação) | 19 de 20 (1) | **0 de 20** | **0 de 20** | **17 de 20** (até 868) |

- **D-1 confirmada:** `WAL/NORMAL` perde mais que `WAL/FULL` (17/20 × 0/20; Fisher, p Holm < 0,001). É o custo do ganho de H-3.
- **D-2 confirmada:** o padrão perde mais que `DELETE/EXTRA` (20/20 × 0/20; p Holm < 0,001). Com `FULL`, o SQLite não sincroniza a pasta depois de apagar o *journal*; na queda, o *journal* "volta" e desfaz a última transação confirmada. O `EXTRA` corrige isso.
- **Travar o app não perde nada** (0 de 150): o risco está só na queda do sistema ou de energia. **250 de 250 bancos íntegros**: as perdas são de transações recentes, nunca corrupção.

### 7.3 Concorrência (leitura de telas com escrita em segundo plano)

| Ambiente | Telas lidas em 3 s (de 600): DELETE × WAL | Pior leitura: DELETE × WAL | C-1 | C-2 (escritor no WAL) |
| --- | ---: | ---: | --- | --- |
| Notebook · Windows (processos) | **8 × 600** | 3.982 ms × 3,6 ms | confirmada (p Holm < 0,001) | 3,19× (p Holm < 0,001) |
| iPhone 11 · iOS (threads) | **317 × 600** | 580 ms × 5,8 ms | confirmada (p Holm < 0,001) | 6,61× (p Holm < 0,001) |

Um quadro de tela tem 16 ms. No padrão, quem grava bloqueia quem lê, e a tela congelaria; no WAL, a pior leitura cabe num quadro.

### 7.4 Replicação em 6 ambientes

| Comparação | Faixa da razão nos 6 ambientes | Mesma direção | Mesma conclusão |
| --- | ---: | :---: | :---: |
| H-1 Escrita: WAL × DELETE | 1,95× a 7,46× | 6/6 | 6/6 |
| H-2 Leitura avulsa: WAL × DELETE | 2,00× a 7,58× | 6/6 | 6/6 |
| H-3 Escrita no WAL: NORMAL × FULL | 7,22× a 442× | 6/6 | 6/6 |
| E-1 Leitura em 1 transação | 0,99× a 1,00× | 5/6 | 4/6 |
| E-2 Escrita no DELETE: NORMAL × FULL | 1,10× a 1,46× | 6/6 | 6/6 |

A direção se repete em **29 de 30** pares e a conclusão em 28 de 30. A exceção é E-1, cujo efeito é praticamente nulo em todos os ambientes. A **magnitude** muda bastante (o custo de sincronizar o disco depende do sistema e do hardware), por isso afirmamos direção e ordem de grandeza. Tabela completa em [`robustez.md`](robustez.md).

### 7.5 Configurações em produção (pesquisa documental, acesso em 19/11/2026)

| Quem | journal | synchronous |
| --- | --- | --- |
| SQLite (padrão da biblioteca) | DELETE | FULL |
| Python `sqlite3` (verificado localmente) | DELETE | FULL |
| Android `SQLiteDatabase` (Android 9+) e Room | WAL | não informado |
| Apple Core Data (iOS 7+) | WAL | não informado |
| Firefox (histórico e favoritos) | WAL | FULL |

Fontes com link na tabela da seção 1 de [`impacto.md`](impacto.md).

## 8. Ameaças à validade

Resumo das principais; a tabela completa, com os 4 tipos, mitigação e situação, está em [`ameacas_validade.md`](ameacas_validade.md).

| Tipo | Ameaça principal | Como foi tratada | Situação |
| --- | --- | --- | --- |
| Conclusão | Poder para efeitos de 1–2% | Simulado: 58% para 2%, 100% para 5%. Não afirmamos igualdade em E-1. | Parcial |
| Conclusão | Múltiplas comparações | Holm em cada família confirmatória | Aplicada |
| Interna | Ordem, aquecimento, processos em segundo plano | Blocos com ordem sorteada; coleta repetida com a máquina ociosa | Aplicada |
| Interna | Perdas escondidas por atraso na contagem; queda que não é queda | Escritor em passo único; `sysrq b` e conferência do `boot_id` | Aplicada |
| Construto | Leitura avulsa mede o custo de abrir transação | Carga E-1 separa os dois efeitos | Aplicada |
| Construto | Durabilidade só pela documentação | Medida em 250 falhas | Aplicada |
| Externa | Uma máquina | Replicação em 6 ambientes; magnitude varia | Parcial |
| Externa | Sem Android; queda só no Linux; carga sintética | Declarado como limitação | Residual |

## 9. Impacto: o que o resultado significa para quem usa o SQLite

Conta completa, fontes e cenário em [`impacto.md`](impacto.md).

1. **Velocidade:** trocar o padrão por `WAL/FULL` economiza de **0,37 ms a 4,80 ms por gravação** (49% a 87% do tempo de cada uma). No iPhone 11: de 1,06 ms para 0,14 ms, ou **15,3 minutos a menos a cada 1 milhão de gravações**.
2. **Tela:** com uma sincronização em segundo plano, o padrão leu 8 (notebook) e 317 (iPhone) de 600 telas; o WAL, todas.
3. **Dados:** o padrão perdeu a última gravação confirmada em **todas as 20 quedas** simuladas; o `WAL/FULL`, em nenhuma.
4. **Ordem de grandeza (cenário):** com a economia medida no iPhone (0,92 ms), **uma única gravação por dia** em cada um dos 2,5 bilhões de dispositivos Apple somaria **639 horas de espera por dia** no padrão. É o custo que Google e Apple evitaram ao adotar o WAL, e que continua recaindo em quem usa o SQLite sem configurar.

**O que não é possível afirmar:** quantas horas o mundo economiza de fato (o cenário tem um parâmetro explícito, uma gravação por aparelho por dia); que aparelhos Apple e Android somam usuários do SQLite (bases e datas diferentes); o comportamento do Android (não medido) e o de uma queda de energia fora do Linux; o `synchronous` que Android e Apple usam (não documentado); o desempenho de apps reais (a carga é sintética).

## 10. Conclusões e limitações

### O que o estudo mostrou

1. **O padrão do SQLite não é a melhor escolha em nenhuma das três dimensões medidas.** `WAL/FULL` foi mais rápido para gravar (1,95× a 7,46× nos 6 ambientes), não bloqueou a leitura e não perdeu dados nas quedas simuladas, enquanto o padrão perdeu a última transação em todas.
2. **O `NORMAL` é uma troca real, não um ganho grátis.** Ele acelera o WAL de 7,22× a 442×, mas perdeu até 868 transações confirmadas numa queda. Só vale para dados que podem ser refeitos.
3. **A documentação estava certa sobre o WAL na escrita e sobre o `NORMAL`, e incompleta sobre a leitura e sobre o padrão.** A leitura avulsa foi 5,31× mais rápida no WAL (a documentação prevê WAL levemente mais lento, o que só aparece com todas as leituras numa transação), e o `DELETE/FULL` perdeu dados confirmados, um risco que a documentação descreve só na página do `EXTRA`.
4. **A direção é robusta, a magnitude não.** Os efeitos apontaram para o mesmo lado em 29 de 30 comparações, de um notebook a um iPhone, mas o tamanho muda mais de 60× entre ambientes (H-3: de 7,22× a 442×).

### O que isso significa para quem usa o SQLite

- **Para quem desenvolve:** se o app usa o SQLite sem configurar (Python, desktop, servidores pequenos), use `PRAGMA journal_mode=WAL` e mantenha `synchronous=FULL`. Se precisar ficar no `DELETE`, use `synchronous=EXTRA`. Use `NORMAL` só para dados descartáveis. A calculadora do dashboard faz essa escolha a partir do quanto o app lê e grava e de quanto tolera perder.
- **Para quem usa os apps:** nas plataformas que já adotaram o WAL (Android e Apple), o app fica mais rápido e a tela não trava enquanto sincroniza. Nos programas que ficam no padrão, uma queda de energia pode apagar a última coisa que o usuário salvou.

### Limitações

- Queda de energia simulada só no Linux (ext4 em WSL2); Windows, macOS, iOS e Android não permitem derrubar o sistema sem acesso de administrador.
- Sem Android: nenhum aparelho disponível a tempo da coleta.
- Cargas sintéticas (transações pequenas, um escritor); apps reais têm transações maiores, índices e mais concorrência.
- Medições via Python; um app nativo teria menos custo por chamada (igual em todas as configurações).
- Poder baixo para diferenças de 1–2% na leitura em transação única.

### Trabalhos futuros

- Repetir a coleta e a concorrência num Android (os comandos estão em [`coleta_celular.md`](coleta_celular.md) e os scripts já reconhecem novos ambientes).
- Medir quedas de energia reais (desligar a fonte) e em outros sistemas de arquivos (NTFS, APFS, F2FS).
- Testar a versão 3.54 e cargas de apps reais (por exemplo, um *trace* de um app de mensagens).
- Medir o `synchronous` efetivo dos apps Android e iOS, que a documentação não informa.

## 11. Reprodutibilidade

```bash
pip install -r requirements.txt
python -m labs.lab05_sqlite.coleta --repeticoes 30 --nome coleta_completa   # desempenho (~4 min)
python -m labs.lab05_sqlite.analise                                          # testes de hipótese (#122)
python -m labs.lab05_sqlite.durabilidade                                     # 250 falhas (~30 min, precisa de WSL2)
python -m labs.lab05_sqlite.concorrencia                                     # leitura x escrita (~15 min)
python -m labs.lab05_sqlite.robustez                                         # replicação, durabilidade, concorrência
python -m labs.lab05_sqlite.impacto                                          # impacto (#125)
streamlit run labs/lab05_sqlite/app.py                                       # dashboard
python -m pytest tests/lab05                                                 # conferência dos dados e dos números
```

- **Semente:** 42 em todas as coletas e reamostragens.
- **Versões:** registradas em cada `labs/lab05_sqlite/data/raw/*_ambiente.json` (SQLite 3.43.2 a 3.50.4; Python 3.14.7 no ambiente principal).
- **Dados brutos:** `labs/lab05_sqlite/data/raw/` (descrição em [`data/README.md`](../../labs/lab05_sqlite/data/README.md)); processados em `labs/lab05_sqlite/data/processed/`.
- **Replicação no GitHub Actions:** workflow `lab05-replicacao.yml` (disparo manual), que baixa os resultados como artefato.
- **Kanban:** snapshots de cada sprint em `data/kanban_snapshots/`.
