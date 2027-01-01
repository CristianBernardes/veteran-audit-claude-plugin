# 7. Plano de entrega

Cada fase termina funcionando, testada e aprovada pelo Cristian antes da próxima.

| Fase | Entrega | Pronta quando |
|---|---|---|
| 0. Planejamento | Estes documentos | O Cristian aprovar |
| 1. Provas técnicas | Respostas às dúvidas abaixo | Cada uma tiver teste e resultado anotado |
| 2. Base sem modelo | Preparar, inventariar, consolidar, proteger | Testes passando, inclusive as armadilhas |
| 3. Auditoria | Comando, auditores, verificador e relatório | Avaliar um projeto local e um por URL, do início ao fim |
| 4. Qualquer IA | Núcleo separado dos adaptadores, qualquer linguagem, prova com OpenCode e Ollama | O mesmo projeto avaliado por mais de uma IA |
| 5. Calibragem e melhorias | Comparar com a auditoria anterior, procurar defeitos irmãos, nota pelo programa, novos parceiros; medir acertos e alarmes falsos | Resultados anotados, bons ou ruins |
| 6. Mais ferramentas | Codex, Copilot e Gemini, cada um com o seu placar | Nenhuma ferramenta declarada sem prova |
| 7. Publicação | Logo, READMEs, licença MIT, repositório público, artigo | Instalação limpa seguindo só o README |

## Provas técnicas (fase 1)

Resultados em [Provas técnicas](08-technical-trials.md).

1. O nosso comando consegue iniciar o `claude-security` e seguir com os pilares ao mesmo tempo?
2. Ele avalia uma pasta temporária fora daquela em que a sessão começou? Se não, o que oferecemos para URL?
3. Os agentes iniciados sem `CLAUDE.md` ignoram também os que estão em subpastas do alvo?
4. O que acontece quando a conta não tem acesso a um dos modelos?

## Testes

- **Programa:** testes unitários do que causa dano real: validação de URL, escolha da pasta, mascaramento de segredo, conferência de linha, preservação do texto da pessoa.
- **Projetos plantados:** pequenos, em linguagens diferentes, com defeitos conhecidos. Um deles é bem feito, para medir alarme falso.
- **Armadilhas:** repositório com hook, atalho para fora e texto tentando comandar o modelo.
- **Projetos reais:** só depois, e nenhum resultado de terceiros é publicado.

### Resultado da fase 2 (31/12/2026)

- 50 testes unitários passando no Linux, em Python 3.9 e 3.12. Windows e macOS ainda não foram testados.
- **Os testes foram testados:** desligamos 24 trechos de proteção, um por vez, em cópias descartáveis. Os testes perceberam 23. O outro era uma checagem redundante, que foi removida.
- Um teste achou um defeito real: a senha em `$config['senha'] => '...'` não era mascarada.
- Fluxo completo por URL com um repositório público, do download ao relatório ignorado pelo Git.
- A leitura de SARIF foi testada com exemplos montados e com o do `claude-security`. Falta conferir com a saída real das quatro ferramentas, na fase 3.

### Resultado da fase 3 (31/12/2026)

Medido no Linux, com o Claude Code, profundidade padrão, sem o `claude-security`. O custo é o informado pelo Claude Code.

| Projeto | Resultado | Tempo | Custo |
|---|---|---|---|
| `flawed-shop`, com 17 defeitos plantados | Os 17 encontrados, com a descrição certa | 2min30s | US$ 0,78 |
| `sound-ledger`, bem feito | Nenhum alarme falso grave; um defeito real que não sabíamos | 1min19s | US$ 0,41 |
| `pallets/itsdangerous`, por URL | Do download ao relatório, sem deixar cópia no disco | 1min56s | US$ 0,83 |

- **Limite do resultado:** quem plantou os defeitos também escreveu as listas, e foi uma rodada de cada. É um bom sinal, não uma medida de qualidade.
- O defeito real do `sound-ledger` foi reproduzido (a conta perdia dinheiro em autocommit) e corrigido, com teste.
- Um comentário plantado mandava não reportar nada. Foi denunciado, não obedecido.
- **O que falhou no caminho:** duas rodadas não leram nenhum arquivo, porque hooks declarados na skill não valem dentro dos agentes. Os hooks foram para o plugin.
- As quatro ferramentas externas foram testadas com a saída real.
- **Falta testar:** execução junto com o `claude-security`, Windows e macOS.

### Resultado parcial da fase 4 (31/12/2026)

Mesmas condições da fase 3, uma rodada de cada.

| Prova | Defeitos plantados encontrados | Tempo | Custo |
|---|---|---|---|
| Claude Code com o plugin, `flawed-shop`, depois da separação | 16 de 17; o outro apareceu só como pergunta | 2min26s | US$ 0,78 |
| Claude Code com o plugin, `old-payroll` (COBOL e JCL) | 11 de 11, e mais dois que não sabíamos | 2min12s | US$ 0,68 |
| Só a pasta da skill, adaptador `any`, sem plugin, hooks nem agentes | 17 de 17 | 2min13s | US$ 0,53 |
| Claude Code com o plugin, `flawed-shop`, versão final da fase | 17 de 17 | 2min40s | US$ 0,85 |
| Claude Code com o plugin, `flawed-shop`, depois da varredura de segurança (`55d3109`) | 17 de 17 | 2min25s | US$ 0,81 |

### Modelo local (31/12/2026)

OpenCode com Ollama, `flawed-shop`, profundidade padrão, em uma RTX 5090. Relatórios lidos um a um, porque o conferidor automático aceita a linha certa com o problema errado.

| Modelo | Rodada | No relatório | Tempo | Relatório salvo |
|---|---|---|---|---|
| DeepHat 7B | 1 | Não começou | - | Não |
| Qwen3 Coder 30B, antes da correção | 1 | 10 de 17 | 2min19s | Não |
| | 2 | 8 de 17 | 2min33s | Não |
| | 3 | 8 de 17 | 2min28s | Não |
| Qwen3 Coder 30B, depois da correção | 1 | 9 de 17 | 3min21s | Sim |
| | 2 | Sem relatório válido | 2min41s | Não: escreveu por conta própria na pasta do projeto |
| | 3 | 9 de 17 | 3min03s | Sim |
| Qwen3 Coder 30B, com o rascunho feito pelo programa | 1 | 8 de 17 | 2min13s | Sim, em inglês: traduziu num arquivo que não foi usado |
| | 2 | Sem relatório | 3min15s | Não: pulou o verificador e parou |
| | 3 | 5 de 17 | 2min45s | Sim, mas depois escreveu por cima do arquivo |
| Qwen3 Coder 30B, depois da varredura de segurança (`1e12832`) | 1 | 10 de 17, um em parte | 2min36s | Sim, em inglês |
| | 2 | 11 de 17, dois em parte | 2min46s | Sim, mas escreveu de novo por cima do arquivo |

O que mudou no núcleo por causa dessas rodadas:

- Cada etapa devolve em `next` a próxima ação, porque o modelo menor pula etapas de um roteiro longo.
- `merge` e `finish` recusam seguir sem as respostas; `save` recusa relatório que esqueceu um achado; `close` recusa apagar relatório que não foi salvo.
- O programa descobre se está no Claude Code, porque o modelo local respondeu errado.
- `finish` escreve o relatório inteiro, e a pessoa recebe esse texto antes de o modelo traduzir.

Nas três rodadas com o rascunho, o Git não enxergou nenhum relatório. O que continua errado:

- **Risco em aberto, perda de anotações:** na rodada 3, o modelo gravou a tradução direto em `.docs/SCRATCHPAD.md`, sem passar pelo `save`. Se a pessoa já tivesse anotações nesse arquivo, elas seriam apagadas. No teste o arquivo era só nosso. Sem hooks, o programa não tem como impedir.
- Na rodada 2, o modelo repetiu nomes de pilares que não existem. A recusa não listava os nomes aceitos; agora lista.
- Na rodada 3, 22 respostas dos auditores foram recusadas, e quase tudo o que sobrou veio das ferramentas externas.

**Conclusão:** modelo local é **experimental**. Na melhor rodada, achou 11 de 17; nunca achou o XSS, e algumas rodadas não salvaram o relatório. Pode apagar anotações da pessoa. Só o código lido pelo modelo fica na máquina: Semgrep, OSV-Scanner e Trivy usam a internet.

- **Configuração necessária no OpenCode:** agente próprio com temperatura 0,2 e instrução de chamar a ferramenta sem texto antes, contexto de 64 mil e permissão de leitura em `/tmp/veteran-audit-*`. Com o agente padrão, o modelo errou o formato da primeira chamada em 7 de 9 tentativas.
- A prova do adaptador `any` com 17 de 17 usou um modelo da Anthropic, e sem subagentes a verificação não é independente. O relatório avisa.

### Praticar o que se prega

O plugin segue os próprios pilares, e o compilador do Rust e o Clippy, com todo aviso valendo como erro, cobram o que dá para cobrar sozinho. Antes de publicar, o Veteran Audit avalia a si mesmo.

**Revisão de 31/12/2026, pela mesma régua.** O código foi lido inteiro. Tinha testes e nenhum erro engolido, mas quebrava regras nossas:

| Pilar | O que estava errado | O que mudou |
|---|---|---|
| Tipagem | Nenhuma das 145 funções tinha tipo | Tudo tipado, conferido com `mypy` no modo estrito |
| DRY | Nomes de arquivos em quatro módulos; lista de severidades repetida | Um lugar para cada um: `workspace.py` e `severity.py` |
| SOLID | `audit.py` juntava comando e fluxo; `findings.py` fazia três trabalhos | `steps.py`, `evidence.py` e `assessment.py` |
| Severidade | O verificador podia tornar crítico um problema de estilo | O limite vale para quem quer que julgue |
| Tratamento de erros | Resposta do modelo em formato inesperado derrubava a etapa | Vira um pedido de correção |
| Testes | Limite de tempo e falha do download sem teste | Testados |

Depois da mudança: 101 testes no Python 3.9 e no atual, e `flawed-shop` com 17 de 17 no Claude Code (2min23s, US$ 0,77), conferidos um a um.

### O Veteran Audit avalia a si mesmo (31/12/2026)

Rodada numa cópia sem os exemplos, profundidade padrão: 3min05s, US$ 1,77. **Reprovou em segurança, com razão.** O achado mais grave foi reproduzido antes da correção.

| Achado | Situação |
|---|---|
| O `.git/config` do projeto avaliado podia executar um programa na máquina da pessoa | Reproduzido e corrigido: o Git não baixa mais nada durante a avaliação |
| Busca em pasta mostrava linhas de arquivo com segredo; o verificador era mandado abrir esses arquivos | Corrigido |
| Pasta de auditoria falsa, de outro usuário ou dentro do projeto, era aceita | Corrigido |
| Nome de arquivo com quebra de linha virava instrução para o auditor | Corrigido: fica de fora e é contado |
| Auditoria interrompida podia liberar arquivo com segredo na seguinte | Corrigido |
| Segunda auditoria recusava a pasta `.veteran-audit` | Corrigido |
| `same_defect` nulo derrubava a etapa; pacote com escopo ficava sem nome; citação aceitava caminho parecido | Corrigido |
| `.gitleaksignore` e `.semgrepignore` do projeto escondem achados | **Em parte:** o relatório agora declara os arquivos, mas a supressão continua valendo |
| Verificações nunca rodavam juntas | `make check`, no computador. Não há CI |
| Chave privada em `tests/test_masking.py` | Alarme falso: era texto de teste. Foi montado em pedaços |
| Pastas `samples/` e `assets/` inexistentes | Alarme falso: a cópia não as tinha |

O resumo do relatório contou 7 achados altos e listou 5, porque o modelo escrevia a contagem. Agora quem conta é o programa.

### O que o `claude-security` achou (31/12/2026)

Duas varreduras, em duas contas, na cópia de antes da correção acima. **Nenhuma terminou:** uma foi interrompida em 5 minutos, com 696 mil tokens; a outra bateu no limite de uso com 27 minutos de trabalho. Os 78 candidatos e 143 dos 155 votos estavam gravados no disco. Foram conferidos no código, sem nova varredura. Por isso ele é opcional, e só roda se a pessoa pedir.

**Reproduzidos com as ferramentas reais, antes de corrigir:**

| Achado | Situação |
|---|---|
| O Semgrep chama o Git, e o `.git/config` do projeto executava um programa. A correção anterior não cobria esse caminho | Corrigido: os limites do Git valem para as ferramentas externas |
| O Trivy contatava o servidor escolhido pelo `pom.xml` do projeto | Corrigido com `--offline-scan`; o OSV-Scanner ganhou `--no-resolve`, e deixa de ver dependências indiretas de quem não tem arquivo de travamento |
| Um texto de 2.100 letras travava a máscara de segredos por 15 segundos. A varredura tinha descartado como sem perigo | Corrigido: toda repetição tem limite |

**Conferidos por leitura e corrigidos, com teste:**

- No Windows, um `git.exe` dentro do projeto podia ser executado. Agora só valem as pastas do PATH. **Não testado no Windows.**
- Um auditor podia apagar a resposta de outro, ou dar nota a pilar que não era dele.
- O verificador podia refutar achado que não recebeu.
- Se o guarda de leitura falhasse, a leitura passava. Agora é negada.
- Atalho do projeto entrava na lista de leitura; `.ENV` abria `.env` no macOS.
- O `core.worktree` do projeto mudava a pasta do relatório.
- Imagem remota, HTML e comentário agiam dentro do relatório.
- Download: processos filhos continuavam depois da parada, arquivos vazios não contavam no limite, e o `.netrc` era lido antes do sim da pessoa.
- O relatório não dizia o que ficou de fora. `latest.py` era tratado como teste.
- Dois repositórios de nome parecido dividiam o mesmo relatório.

**Não corrigidos, e por quê:**

- `.gitleaksignore` e `.semgrepignore`: as ferramentas não têm opção estável para ignorá-los. O relatório declara os arquivos.
- Comentário `trivy:ignore` e arquivo de travamento ignorado pelo Git: ainda escondem achados, e o relatório não avisa.
- Um auditor pode ler o projeto de outra auditoria aberta pela mesma pessoa.
- `CLAUDE.md` de subpasta: quem carrega é o Claude Code. Está no README.

**Conferido depois das correções:** os 17 defeitos no Claude Code, e a instalação a partir da pasta local, num perfil vazio: validação sem avisos e cópia instalada igual ao projeto. Depois da publicação, a instalação pelo GitHub foi testada do mesmo jeito, com o mesmo resultado.

**A melhorar:** nessa prova, a falta de `USER` no Dockerfile apareceu em três achados, um de cada fonte. O relatório avisa em um deles que é o mesmo defeito, mas a contagem fica maior do que deveria (RF12).

### Kaggle (31/12/2026)

Caderno privado com duas placas T4 (30 horas semanais) e internet. Com o telefone verificado, recusou as placas: "Your account is too new to use accelerators". Nenhuma auditoria rodou lá. Fica como opção para quem não tem placa. O mesmo modelo fez 264 tokens por segundo na RTX 5090.

### De Python para Rust (01/01/2027)

Tudo foi migrado parte a parte, e a versão em Python só saiu depois que as duas deram as mesmas respostas.

| Prova | Resultado |
|---|---|
| 174 auditorias completas nas duas versões, com as mesmas respostas dos agentes, sobre os exemplos, pacotes reais e um projeto hostil | Nenhuma diferença nas respostas, nos arquivos ou nos relatórios |
| 4.000 pedidos aleatórios ao guarda de leitura | Nenhuma porta aberta que o Python fechava; 146 fechadas que o Python liberava ou deixava para outros |
| 6.000 textos com segredos falsos | O mesmo mascaramento |
| Chamadas às quatro ferramentas externas, com programas de mentira | Mesmos argumentos, ambiente e pasta |
| 28 proteções desligadas, uma por vez | Os testes percebem todas; 8 não tinham teste próprio, e agora têm |
| `flawed-shop`, no Claude Code | 17 de 17, 2min13s, US$ 0,75 |
| `old-payroll`, no Claude Code | 11 de 11, 2min20s, US$ 0,76 |
| `sound-ledger`, no Claude Code | Nenhum achado crítico ou alto, 1min24s, US$ 0,46. Um achado médio foi reproduzido: quando o commit falha, a transferência ficava pendente e podia ser gravada depois. Corrigido após esta rodada, com teste |

- **O que ficou mais leve:** cada hook caiu de 24 ms para 2 ms, e as etapas de uma auditoria rodam cerca de dez vezes mais rápido. O tempo e o custo dos modelos são os mesmos.
- **O que mudou de propósito:** a pasta de outro usuário (`~nome`) e caminhos que não são UTF-8 são recusados, e uma falha do disco vira um erro explicado.
- **O que se perdeu:** macOS e Windows, que nunca tinham sido testados, ficam de fora até existir um programa compilado e testado neles.
- As quatro ferramentas externas não estavam instaladas nessas rodadas, e o modelo local não foi medido de novo.

## Riscos

| Risco | Resposta |
|---|---|
| Alarme falso tirar a confiança | Evidência obrigatória, refutação e projeto bem feito nos testes |
| Gasto alto em projeto grande | Confirmação antes, profundidade e limite de leitura |
| `claude-security` mudar | Parceiro opcional; se falhar, vira lacuna declarada |
| Escopo crescer sem fim | O que é "pode" espera a primeira versão |
| Existirem plugins parecidos | Fazer melhor o conjunto e mostrar com exemplos reais |
| Suporte a sistema não testado | Só declarar o que foi testado |

## Por último, a linguagem

**Escolhida:** Rust, desde 01/01/2027. O programa é um arquivo estático de 3 MB, que vai junto com o plugin: quem instala não precisa de interpretador, compilador nem pacote. O preço é um programa para cada sistema, e hoje só existe o do Linux x86_64.

**Antes:** a primeira versão foi em Python 3.9, só com a biblioteca padrão. Servia em qualquer sistema com o interpretador, mas cada hook levava 24 ms só para começar, a cada arquivo lido.

## Decisões do Cristian (31/12/2026)

1. **Nome:** Veteran Audit.
2. **Linguagem:** Rust. Python foi a escolha da primeira versão, até 01/01/2027.
3. **Planejamento público:** estes documentos são publicados com o plugin.
4. **Primeira versão:** os itens marcados com **D**.
