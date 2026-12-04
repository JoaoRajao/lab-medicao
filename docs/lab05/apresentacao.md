# Lab05 — Roteiro da apresentação (#127, #130)

**Formato:** reunião simulada com o CTO de uma empresa que mantém um app (seção 8 do enunciado), com **demonstração ao vivo do dashboard**. O dashboard é o material visual: cada parte do roteiro corresponde a uma aba ou a um gráfico, então não há slides separados para manter sincronizados com os dados.

**Por que esse formato:** a pergunta do estudo é uma decisão de engenharia ("que configuração usar?"). Uma reunião com quem decide força a resposta a vir primeiro e cada número a justificar a recomendação, exatamente como o dashboard foi organizado.

**Antes de começar:**

```bash
streamlit run labs/lab05_sqlite/app.py
```

Ou usar a versão publicada: <https://joaorajao-lab-medicao-labslab04-ciapp-jw2ure.streamlit.app/lab05> (abrir alguns minutos antes: o Streamlit Cloud "acorda" o app no primeiro acesso). Abrir em tela cheia (`F11`), zoom do navegador em 110%, na aba **📊 Evidências**. Deixar o [relatório final](relatorio_final.md) aberto em outra aba para perguntas.

**Papéis:** um integrante faz o papel do grupo (apresentador) e outro, o do CTO (perguntas em itálico). A divisão abaixo é uma sugestão; o professor pode pedir a qualquer integrante qualquer parte, então **todos ensaiam o roteiro inteiro**.

| Bloco | Tempo | Quem (sugestão) | Onde no dashboard |
| --- | ---: | --- | --- |
| 1. A decisão | 1:00 | Pedro | Topo: resposta e 4 números |
| 2. O software e a pergunta | 1:30 | Salomão | Aba 🔬 Como medimos |
| 3. Como medimos | 1:30 | Salomão | Aba 🔬 Como medimos |
| 4. Evidências | 3:00 | João e Pedro | Aba 📊 Evidências (gráficos 1 a 4) |
| 5. Impacto | 1:30 | João | Aba 🌍 Impacto |
| 6. Decida para o seu app | 1:00 | Pedro | Aba 🧭 Decida para o seu app |
| 7. Limites e fechamento | 0:30 | Salomão | Aba ⚠️ Limites |
| **Total** | **10:00** | | |

---

## 1. A decisão (1:00) — topo do dashboard

> *CTO: "Nosso app usa SQLite do jeito que vem. Vale a pena mexer?"*

- "Vale. A recomendação é uma linha: troque o padrão `DELETE/FULL` por `WAL/FULL`."
- Ler os três pontos da caixa: **grava 3,16× mais rápido**, **perdeu dados em 0 de 20 quedas de energia contra 20 de 20 do padrão**, **não trava a tela (600 de 600 telas contra 8)**.
- "E isso se repetiu em 29 de 30 comparações, em 6 ambientes, incluindo um iPhone."
- Abrir **📖 Termos usados** por 10 s: `DELETE` copia e apaga um arquivo de backup; `WAL` anota as mudanças num arquivo à parte; `FULL`/`NORMAL` é quantas vezes o SQLite obriga o disco a gravar de verdade.

## 2. O software e a pergunta (1:30) — aba 🔬 Como medimos

> *CTO: "Por que eu deveria confiar que isso vale para o nosso caso?"*

- **Real, em operação e de alto impacto:** domínio público, versões novas em 2026 (3.54.1 em 16/10), embutido em Android, iOS, Windows, Chrome, Firefox e Python, **mais de 1 trilhão de bancos em uso** (sqlite.org).
- **Não é mineração de repositório:** medimos o SQLite rodando, nas versões que vêm de fábrica (Python, Ubuntu, iOS).
- **A pergunta:** quanto o *journal* e a sincronização mudam a velocidade, **e o que se perde em durabilidade em troca**. O "em troca" é a contramétrica (Goodhart): só velocidade levaria a recomendar `NORMAL`, que perde dados.
- **Caminhos combinados:** experimento no nosso ambiente + pesquisa documental do que Android, Apple, Firefox e Python usam.

## 3. Como medimos (1:30) — aba 🔬 Como medimos

- **Desempenho:** fatorial 2 × 2, 30 blocos com ordem sorteada, banco novo por medição, 3 cargas. Wilcoxon pareado (os dados são assimétricos), Holm, razão das medianas com IC 95%.
- **Durabilidade:** 250 falhas provocadas. Queda do sistema no Linux com `sysrq b` (testamos que `wsl --shutdown` grava o cache antes e não serve); o escritor só faz o próximo *commit* depois que o controlador registra o anterior.
- **Concorrência:** uma lista lida a cada 5 ms enquanto outra conexão grava; hipóteses C-1 e C-2 registradas antes da coleta.
- **Replicação:** a mesma coleta em 6 ambientes (notebook Windows e Linux, GitHub Actions Ubuntu/Windows/macOS, iPhone 11).
- Mostrar a tabela das **7 categorias**: aplicada, explicativa, quantitativa, experimental + documental, transversal, laboratório; evidência **alta para a direção, moderada para a generalização**.
- **Reaproveitado:** Kanban e coleta por script (Lab01), desenho com tratamentos e piloto (Lab02), a pergunta "o que acontece quando falha" (Lab03), teste pela escala, simulação de poder e dashboard (Lab04).

## 4. Evidências (3:00) — aba 📊 Evidências

> *CTO: "Mostre os números."*

1. **Gráfico 1 (45 s):** "À direita da linha, a primeira configuração é mais rápida. WAL grava **3,16×** mais rápido; o `NORMAL` acelera o WAL **168×**. Na leitura em uma transação, a diferença some: a vantagem do WAL vem do custo de abrir cada transação." Se perguntarem de E-1: "compatível com os 1–2% da documentação, mas 30 blocos só têm 58% de poder para detectar 2%; não afirmamos igualdade."
2. **Gráfico 2 (60 s), o achado principal:** "O padrão perdeu a última transação confirmada em **20 de 20** quedas. Ele apaga o backup, mas não obriga o disco a gravar esse apagamento; depois da queda, o backup volta e desfaz a transação. O `EXTRA` e o `WAL/FULL` não perderam nada. O `WAL/NORMAL` perdeu até **868** de uma vez." Reforçar: travar o app não perdeu nada (0 de 150) e **250 de 250 bancos íntegros**.
3. **Gráfico 3 (45 s):** "Com uma sincronização em segundo plano, o padrão leu **8** de 600 telas no notebook e **317** no iPhone; a pior leitura levou quase 4 s. Um quadro de tela tem 16 ms. No WAL, **600 de 600**."
4. **Gráfico 4 (30 s):** clicar na legenda para esconder e mostrar o iPhone. "A direção se repete em **29 de 30**; a magnitude muda muito (o `NORMAL` vai de 7× a 442×). Por isso recomendamos uma configuração, não prometemos um número."

## 5. Impacto (1:30) — aba 🌍 Impacto

> *CTO: "E isso importa fora do laboratório?"*

- "Android e Apple **já usam WAL por padrão**, e o Firefox usa exatamente `WAL/FULL`. Quem fica no padrão são os apps que não configuram nada, inclusive qualquer programa Python."
- **Gráfico 5:** o `WAL/FULL` economiza de **0,37 ms a 4,80 ms por gravação** (49% a 87%); no iPhone, **15,3 minutos a cada milhão de gravações**.
- **Cenário (deixar claro que é cenário):** "0,92 ms × 2,5 bilhões de aparelhos Apple × uma gravação por dia = **639 horas de espera por dia**. É o custo que a Apple e o Google evitaram ao adotar o WAL."
- **O que não afirmamos:** que o mundo economiza 639 horas (o parâmetro é nosso), que Apple e Android somam usuários do SQLite, nada sobre Android medido.

## 6. Decida para o seu app (1:00) — aba 🧭 Decida para o seu app

> *CTO: "No nosso app, perder a última mensagem é inaceitável."*

- Selecionar **"Inaceitável"** → recomendação `WAL/FULL`.
- Selecionar **"Ruim, mas tolerável"** e **arrastar o controle de ritmo** devagar: o gráfico muda enquanto arrasta, e a estrela passa para o `NORMAL` quando o `WAL/FULL` passa de 1% do tempo gravando ou de meio quadro por gravação.
- "A calculadora usa os números medidos no ambiente escolhido; dá para trocar para o iPhone."

## 7. Limites e fechamento (0:30) — aba ⚠️ Limites

- "Limites: queda de energia só no Linux, sem Android, carga sintética. Estão todos na tabela de ameaças, com o que fizemos para cada uma."
- **Fechamento:** "O que o estudo mostrou: o padrão do SQLite perde nas três dimensões que medimos. O que isso significa para quem usa: uma linha, `PRAGMA journal_mode=WAL`, deixa o app mais rápido, sem travar a tela e sem perder o que o usuário salvou."

---

## Perguntas prováveis (todos devem saber responder)

| Pergunta | Resposta curta | Onde está |
| --- | --- | --- |
| Por que Wilcoxon e não teste t? | Vazões assimétricas e com atípicos; desenho pareado por bloco. O teste t foi feito como sensibilidade e deu as mesmas conclusões. | Relatório, 4.3 |
| Por que razão das medianas? | Escala de razão permite "X vezes"; mediana é robusta a atípicos. IC por *bootstrap* pareado. | Relatório, 5 |
| Como sabem que a queda foi de verdade? | Cada rodada confere que o `boot_id` do Linux mudou; `sysrq b` reinicia sem gravar o cache. | Ameaças, interna |
| Por que o padrão perde dados se é `FULL`? | Com `FULL` no modo DELETE, o SQLite não sincroniza a pasta depois de apagar o *journal*; o apagamento é o que confirma a transação. `EXTRA` sincroniza e não perdeu nada. | Robustez, 2 |
| Por que não testaram a durabilidade no iPhone? | O iOS não permite derrubar o sistema sem acesso de administrador. | Ameaças, externa |
| Por que não há Android? | Nenhum aparelho disponível a tempo; scripts e comandos prontos. Para o Android, fica a documentação oficial (WAL por padrão). | Relatório, 10 |
| E-1 mostra que a leitura é igual? | Não: mostra que não detectamos diferença. Poder de 58% para 2%. | Resultados, 2 |
| As métricas DORA não se aplicam? | Medem a operação de um serviço (implantações, incidentes); uma biblioteca embutida não tem. Reaproveitamos a pergunta sobre falhas. | Relatório, 5 e 6 |
| O GitHub Actions não é ruidoso? | Sim: por isso só serve para conferir a direção, não a magnitude. | Ameaças, externa |
| Qual o nível de evidência? | Alto para validade interna e para a direção; moderado para a generalização. | Relatório, 3 |

## Ensaio

- [ ] Ensaio cronometrado completo (meta: 9:30, deixando 30 s de folga).
- [ ] Cada integrante apresenta pelo menos uma vez um bloco que não é o seu.
- [ ] Testar o dashboard no computador da apresentação (ou levar o notebook) e ter o relatório aberto como reserva se o Streamlit falhar.
