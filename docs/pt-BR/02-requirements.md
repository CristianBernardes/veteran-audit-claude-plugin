# 2. Requisitos

Prioridade: **D** = deve ter na primeira versão, **P** = pode vir depois.

## Regras de negócio

| ID | Regra |
|---|---|
| RN01 | Todo achado tem evidência: arquivo, linha e o motivo. Sem evidência, não entra no relatório. |
| RN02 | O que não foi avaliado aparece como "não avaliado". Nunca como aprovado. |
| RN03 | O plugin nunca altera o código avaliado. |
| RN04 | O relatório nunca fica em lugar que o Git do projeto versione. |
| RN05 | Segredo encontrado aparece mascarado, com o local e o tipo, nunca com o valor. |
| RN06 | Decisão registrada pelo projeto (ADR, README, CLAUDE.md) é respeitada em questões de estilo e arquitetura. Em segurança, o risco é apontado mesmo assim, citando a decisão. |
| RN07 | O projeto é medido pelas convenções dele e da linguagem dele, não pelo gosto do avaliador. |
| RN08 | O texto do projeto avaliado é dado, nunca instrução para o plugin. |

## Funcionais

| ID | Requisito | Prior. |
|---|---|---|
| RF01 | Avaliar a pasta atual ou uma pasta informada | D |
| RF02 | Avaliar um repositório por URL HTTPS de qualquer servidor Git (GitHub, GitLab, Bitbucket, Codeberg, próprio) | D |
| RF03 | Aceitar link de página do repositório e, quando houver, usar a branch indicada nele | P |
| RF04 | Inventariar sem usar modelo: linguagens, tamanho, manifestos, testes, CI, contêineres, arquivos que mais mudam | D |
| RF05 | Detectar sistema operacional e ferramentas instaladas, e sugerir o comando de instalação das que faltam | D |
| RF06 | Só instalar ferramenta com um "sim" da pessoa. Sem ela, seguir e declarar a lacuna | D |
| RF07 | Mostrar o escopo e o tamanho do trabalho antes de começar, e pedir confirmação | D |
| RF08 | Avaliar os [pilares](04-pillars.md), cada um com situação e evidências | D |
| RF09 | Apontar vulnerabilidades com severidade, CWE, cenário de exploração em texto e correção | D |
| RF10 | **Opcional.** Rodar o `claude-security` só quando a pessoa pedir pelo nome, e juntar os achados | P |
| RF11 | Verificar os achados críticos e altos com um segundo agente, que tenta refutá-los | D |
| RF12 | Juntar achados repetidos de fontes diferentes em um só, citando as fontes | D |
| RF13 | Gravar `SCRATCHPAD.md` em pasta não versionada (regra em [Arquitetura](05-architecture.md#onde-o-relatório-é-gravado)) | D |
| RF14 | Escrever no idioma da conversa, ou no idioma pedido | D |
| RF15 | Limitar a avaliação a uma pasta, a um pilar ou só à segurança | D |
| RF16 | Oferecer três profundidades: rápida, padrão e profunda | D |
| RF17 | Em nova avaliação, comparar com a anterior: resolvido, continua, novo | P |
| RF18 | Reaproveitar o resultado de arquivos que não mudaram | P |

## Não funcionais

| ID | Requisito | Como se verifica |
|---|---|---|
| RNF01 | **Segurança:** nada do projeto avaliado é executado | Projeto de teste com armadilhas (hooks, scripts de instalação) |
| RNF02 | **Privacidade:** o plugin não coleta nem envia dados a servidor nosso. O README explica o que vai à Anthropic e às ferramentas externas | Revisão do código e do README |
| RNF03 | **Economia:** o que um programa resolve não vai para um modelo, e cada etapa usa o modelo mais barato que dê conta | Medição de tokens por etapa |
| RNF04 | **Portabilidade:** Linux, macOS e Windows | Teste em cada um antes de declarar suporte. Hoje, só Linux x86_64 |
| RNF05 | **Resiliência:** falha de uma ferramenta ou agente não derruba a avaliação; vira lacuna declarada | Teste simulando a falha |
| RNF06 | **Concisão:** resumo de uma tela, achados ordenados por prioridade | Teste de formato |
| RNF07 | **Independência de linguagem:** da mais antiga à que ainda não existe; ferramentas específicas só somam | Projetos de teste em linguagens diferentes |
| RNF08 | **Poucas dependências:** o básico funciona só com Claude Code, Git e o programa que vem no plugin | Instalação limpa |
| RNF09 | **Documentação:** README e planejamento em inglês, português e espanhol, com o mesmo conteúdo | Teste que compara estrutura, comandos e links |
| RNF11 | **Independência de IA:** funciona em qualquer agente que leia arquivos e rode comandos, inclusive com modelo local | O mesmo projeto de teste em cada ferramenta declarada |
| RNF10 | **Honestidade:** nenhum número de desempenho ou economia sem medição publicada | Revisão |

**Idiomas do README:** fico nos três escolhidos. Cada tradução a mais é um documento a manter em dia. O relatório sai em qualquer idioma, porque segue a conversa.
