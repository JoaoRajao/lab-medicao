# Lab05 — Ameaças à validade (#123, revisão final #126)

> **Versão final (S03).** Revisada depois da análise (#122), da durabilidade medida, da concorrência e da replicação em 6 ambientes (#137). Os números vêm de [`resultados.md`](resultados.md) e de [`robustez.md`](robustez.md), ambos gerados a partir dos dados versionados.

Coluna **Situação**:
- **Aplicada**: a mitigação foi feita e conferida (código, teste automatizado ou dados versionados).
- **Parcial**: a mitigação reduz o risco, mas sobra uma parte declarada como limitação.
- **Residual**: não há como mitigar no escopo do lab; vira limitação declarada.

## 1. Validade de conclusão

A relação entre configuração e desempenho é estatisticamente confiável?

| Ameaça | Risco no nosso estudo | Mitigação | Situação |
| --- | --- | --- | --- |
| Baixo poder estatístico | Com poucas repetições, um efeito real pequeno (ex.: leitura 1–2% mais lenta no WAL) pode passar despercebido. | 30 blocos. Para os efeitos do piloto, erro tipo I simulado entre 4,4% e 5,0% e poder de **100%** em H-1, H-2 e H-3 (esperado, porque os efeitos são grandes). Para efeitos pequenos na leitura em transação única (`simulacao_poder_efeitos_pequenos.csv`): poder de **18%** para 1%, **58%** para 2% e **100%** para 5%. | Parcial: aplicada para efeitos ≥ 5%; **residual para efeitos de 1–2%** |
| Pressupostos do teste violados | As vazões são assimétricas e têm valores atípicos; um teste t poderia errar o p-valor. | Wilcoxon pareado por bloco (não paramétrico); teste t pareado como sensibilidade coincidiu em todas as conclusões. Durabilidade (contagens) com teste exato de Fisher e intervalos exatos de Clopper-Pearson. | Aplicada |
| Múltiplas comparações | Várias hipóteses com α = 0,05 inflam a chance de algum falso positivo. | Holm em cada família confirmatória: H-1 a H-3 (p_Holm = 2,79 × 10⁻⁹), as duas comparações de durabilidade e C-1/C-2 da concorrência (p_Holm < 0,001). Exploratórias (E-1, E-2) reportadas como tal. | Aplicada |
| Confiabilidade das medidas | Ruído do sistema operacional e resolução do relógio afetam medições muito curtas. | `time.perf_counter()` (resolução abaixo de 1 µs); 500 escritas e 5.000 leituras por medição; CV da vazão entre 3,0% e 6,1%. | Aplicada |
| *Fishing* (procurar o resultado) | Escolher a métrica ou o teste depois de ver os dados. | H-1 a H-3 registradas na proposta (S01) antes da coleta; C-1 e C-2 registradas no código antes da coleta de concorrência. Extras reportados como exploratórios, inclusive os que contrariam a documentação. | Aplicada |
| Significância sem relevância | Com muitas operações, diferenças pequenas ficam significativas. | Tamanho do efeito sempre ao lado do p: razão das medianas com IC 95% por *bootstrap* e rank-bisserial. Em E-1, a diferença de menos de 2% foi tratada como desprezível mesmo quando significativa em algum ambiente. | Aplicada |

## 2. Validade interna

A diferença observada é causada pela configuração, e não por outro fator?

| Ameaça | Risco no nosso estudo | Mitigação | Situação |
| --- | --- | --- | --- |
| Efeito de ordem e aquecimento | Cache, temperatura e *turbo* da CPU mudam ao longo da coleta. | Blocos completos com ordem sorteada (semente fixa); análise pareada por bloco (conferido em `tests/lab05/test_dados.py`). | Aplicada |
| Estado residual entre medições | Um banco reaproveitado carregaria `-wal`, `-journal` e cache da medição anterior. | Banco novo a cada medição; arquivos auxiliares apagados ao final. Na durabilidade, nome de arquivo único por rodada. | Aplicada |
| Atividade em segundo plano | Antivírus e indexação do Windows disputam o disco. | A primeira execução da coleta completa foi descartada e repetida com a máquina ociosa. Regra 3 × IQR: 0 atípicos na vazão e 13 em latência, mantidos nos testes. | Aplicada |
| Instrumentação | O SQLite ignora `PRAGMA` inválido sem avisar. | O script recusa valores fora do experimento e confere o valor efetivo antes de medir (teste automatizado). | Aplicada |
| Atraso na contagem de perdas | Se o controlador do teste de durabilidade registrasse os *commits* com atraso, perdas reais ficariam escondidas. | Protocolo em passo único (*lockstep*): o escritor só faz o próximo *commit* depois que o controlador confirma ter registrado o anterior. Cada queda confere que o Linux de fato reiniciou (`boot_id` muda). | Aplicada |
| Simulação da queda de energia | `wsl --terminate` e `wsl --shutdown` gravam o cache antes de desligar e não simulam queda. | Testados e descartados; usado `echo b > /proc/sysrq-trigger`, que reinicia sem gravar o cache nem desmontar o disco. | Aplicada |
| Diferenças entre máquinas | A máquina poderia se confundir com o tratamento. | Cada ambiente é analisado separadamente, com todas as configurações; o ambiente nunca é tratamento. | Aplicada |

## 3. Validade de construto

As métricas representam o que queremos dizer com "desempenho" e "durabilidade"?

| Ameaça | Risco no nosso estudo | Mitigação | Situação |
| --- | --- | --- | --- |
| Viés de operação única | Uma carga só não representa "escrita" ou "leitura" em geral. | Três cargas de desempenho, mais a carga de concorrência (leitura de telas com escrita em segundo plano); vazão, latência mediana, p95 e p99. | Aplicada |
| Leitura em *autocommit* | Cada consulta como transação própria mede também o custo de travar o arquivo. | Carga extra com as 5.000 leituras numa transação (E-1): **sem diferença detectável** (0,99×; IC 95% [0,97; 1,02]; p = 0,626), compatível com os "1–2% mais lento" da documentação, sem que o experimento consiga distinguir isso de zero. Os 5,31× de H-2 valem para consultas avulsas. | Aplicada |
| Durabilidade só pela documentação | M6 era uma citação do fornecedor, não uma medida. | **Medida:** 250 falhas provocadas. Queda do sistema: `DELETE/FULL` perdeu a última transação em 20 de 20; `WAL/FULL` e `DELETE/EXTRA` em 0 de 20; `WAL/NORMAL` em 17 de 20 (até 868). Processo encerrado à força: 0 de 150. 250 de 250 bancos íntegros. | Aplicada |
| Métrica "jogável" (Goodhart) | Otimizar só transações por segundo levaria a recomendar `NORMAL` (ou `OFF`) e perder dados. | Durabilidade medida como contramétrica; a recomendação (dashboard e calculadora) nunca mostra ganho de velocidade sem o custo em perda de dados. | Aplicada |
| Expectativa dos pesquisadores | As hipóteses vêm da documentação, e o grupo poderia ler os dados a favor dela. | Análise automatizada a partir de CSV versionado; números do dashboard calculados dos dados (testes em `tests/lab05/test_painel.py`); resultados contrários à documentação (H-2) e ao senso comum (perda no `DELETE/FULL`) reportados integralmente. | Aplicada |

## 4. Validade externa

Os resultados valem para outros ambientes e para quem usa o SQLite em produção?

| Ameaça | Risco no nosso estudo | Mitigação | Situação |
| --- | --- | --- | --- |
| Uma máquina e um sistema | O custo de sincronizar o disco varia muito entre discos e sistemas. | **Replicação em 6 ambientes** (Windows e Linux no notebook, GitHub Actions com Ubuntu, Windows e macOS, iPhone 11): direção repetida em 29 de 30 pares e conclusão em 28 de 30. A **magnitude** muda (H-3 vai de 7,22× a 442×), por isso afirmamos direção e ordem de grandeza, não um número universal. | Parcial: direção aplicada; magnitude residual |
| Ambientes de nuvem compartilhados | As máquinas do GitHub Actions são virtuais e dividem hardware com outros usuários. | Usadas só para conferir a direção, não a magnitude. | Aplicada |
| Celulares | Os números de impacto falam de celulares, e o experimento principal rodou num notebook. | Coleta completa e concorrência repetidas no iPhone 11 (SQLite 3.43.2 do iOS). No iPhone, o escritor roda em *thread* (o iOS não permite iniciar processos); no PC, *thread* e processo deram o mesmo padrão. **Não conseguimos um aparelho Android** para coletar. | Parcial: iOS coberto; **Android residual** |
| Durabilidade em um só sistema | A queda foi simulada só no Linux (ext4 dentro do WSL2, com disco virtual). Windows, macOS, iOS e Android não permitem derrubar o sistema sem acesso de administrador. Na Apple, o `FULL` não força a gravação física por padrão (`fullfsync`). | Declarado: os resultados de perda valem para Linux/ext4; nos outros sistemas, o comportamento pode ser diferente. | Residual |
| Carga sintética | Apps reais misturam leituras e escritas, transações maiores e índices. | Escopo declarado (transações pequenas, um escritor). A carga de concorrência aproxima o caso "sincronização em segundo plano com a tela aberta". | Parcial |
| Versão | A linha atual é a 3.54; medimos de 3.43.2 a 3.50.4. | Todas as versões medidas são as que vêm de fábrica nos ambientes (iOS, Ubuntu, Python) e a 3.50 ainda recebe correções; a direção se manteve nas três versões. | Parcial |
| *Driver* Python | O módulo `sqlite3` acrescenta um custo por chamada que um app em C, Kotlin ou Swift não teria. | O custo é igual em todas as configurações; os valores absolutos são apresentados como "via Python". | Residual |
| Extrapolação do impacto | Multiplicar o ganho por "bilhões de dispositivos" supõe a mesma configuração e a mesma carga em todos. | A seção de impacto ([`impacto.md`](impacto.md), #125) mostra a conta por unidade (por transação e por milhão de transações), separa o que é medido do que é cenário e lista o que não pode ser afirmado. | Aplicada |

## 5. Ligação com o nível de evidência (7 categorias)

| Ameaça que sobra | Efeito no nível de evidência |
| --- | --- |
| Poder baixo para efeitos de 1–2% | Não afeta as conclusões principais (efeitos de 3× a 442×). Só impede afirmar que a leitura em transação única é *igual* no WAL e no DELETE. |
| Magnitude muda entre ambientes | A evidência é **alta para a direção** (29 de 30) e **moderada para a magnitude**. |
| Durabilidade só no Linux | Evidência causal alta para Linux/ext4; para outros sistemas, a perda no `DELETE/FULL` é plausível (o mecanismo está na documentação), mas não medida. |
| Sem Android, carga sintética, *driver* Python | Limitam a generalização para apps reais; o estudo recomenda uma configuração, não promete um ganho exato. |

Esse quadro é o que sustenta a classificação final do nível de evidência na seção 3 do [relatório final](relatorio_final.md): **alto para validade interna e para a direção dos efeitos; moderado para validade externa**.
