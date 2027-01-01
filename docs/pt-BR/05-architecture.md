# 5. Arquitetura

## Fluxo

```text
 pasta ou URL
      |
 1. Preparar      programa valida o alvo; se URL, baixa em pasta temporária
 2. Inventariar   programa linguagens, tamanho, arquivos centrais, ferramentas
      |
 3. Confirmar     pessoa   vê escopo e profundidade, diz sim ou não
      |
      +-- 4a. Ferramentas        programa Gitleaks, Semgrep, OSV-Scanner, Trivy
      +-- 4b. Auditores A a D    agentes  pilares, em paralelo
      +-- 4c. Segurança          auditor E, ou claude-security se a pessoa pedir
      |
 5. Consolidar    programa confere arquivo e linha, junta repetidos, mascara segredos
 6. Verificar     agente   tenta refutar os achados críticos e altos
 7. Escrever      sessão   SCRATCHPAD.md no idioma da conversa
 8. Proteger      programa confirma que o Git ignora o arquivo, grava e apaga a cópia temporária
```

Quando a pessoa pede o `claude-security`, os auditores A a D começam **antes** dele, porque ele ocupa a sessão até terminar. Ele também faz a própria confirmação de custo, e o nosso plugin nunca responde por ela.

## Quem faz o quê

O critério é o custo do erro: tarefa mecânica vai para programa, leitura em volume para o modelo intermediário, julgamento difícil para o mais forte.

| Etapa | Executor | Motivo |
|---|---|---|
| Inventário, consolidação, conferência, proteção | Programa | Resposta exata, sem gastar tokens |
| Resumir manifestos, configuração e documentação | `haiku` | Volume alto, julgamento baixo |
| Auditores A a E | `sonnet` | Lê bastante código com bom julgamento |
| Refutar achados críticos e altos | `opus` | Poucos itens, erro caro |
| Visão geral da arquitetura, só na profunda | `fable`; se falhar, `opus` | Raciocínio longo sobre o todo |
| Conversa e relatório | Modelo da sessão | Já tem o contexto e o idioma |

- Usamos os apelidos (`haiku`, `sonnet`, `opus`, `fable`), não versões fixas, para acompanhar os lançamentos.
- O Fable fica fora da parte de segurança: a documentação do `claude-security` avisa que as proteções dele podem marcar esse tipo de pedido e repassá-lo ao Opus.
- O `claude-security` escolhe os próprios modelos: a maior parte dele roda no modelo da sessão.
- A distribuição acima é hipótese. A fase 4 mede e ajusta.

## Economia de tokens

1. **Programa antes de modelo.** O auditor recebe a lista pronta, não procura o que ler.
2. **Prioridade de leitura.** Primeiro entradas externas, autenticação, dinheiro, dados e os arquivos grandes que mais mudam. Gerados, mínimos e bibliotecas embutidas ficam fora.
3. **Cada arquivo vai a poucos auditores.** Quem avalia testes não relê a camada de banco.
4. **Resposta curta e estruturada.** O auditor devolve achados, não redação nem trechos longos.
5. **Verificação só no que é caro errar:** críticos e altos.
6. **Sem trabalho dobrado:** com o `claude-security`, o auditor E não roda.
7. **Contexto isolado.** Os auditores não herdam a conversa.

| Profundidade | Leitura | Agentes |
|---|---|---|
| Rápida | Ferramentas e arquivos centrais | Um auditor geral e a verificação |
| Padrão | Arquivos prioritários de cada grupo | Auditores A a E e a verificação |
| Profunda | O máximo possível, em lotes | Os da padrão, com mais lotes, e a visão de arquitetura |

## Formato de um achado

```json
{
  "pillar": "security",
  "severity": "high",
  "file": "src/pedidos.php",
  "line": 42,
  "title": "Consulta SQL montada com texto do usuário",
  "reason": "O parâmetro 'busca' chega à consulta sem tratamento",
  "scenario": "Quem altera o parâmetro lê os pedidos de outros clientes",
  "fix": "Usar parâmetro vinculado",
  "cwe": "CWE-89"
}
```

O código e os nomes dos campos ficam em inglês, porque o projeto é internacional. O texto segue o idioma da conversa. A fonte é acrescentada pelo programa.

O auditor também envia `quote`, a cópia exata da linha. O programa procura o trecho no arquivo: se não existir perto da linha informada, o achado é recusado; se estiver em linha próxima, o número é corrigido. O texto dos achados é escrito em inglês e traduzido só no relatório.

### Como os repetidos são juntados

| Situação | O que o programa faz |
|---|---|
| Mesma fraqueza (CWE), fontes diferentes, até 3 linhas de distância | Junta e cita as fontes |
| Mesma linha e mesmo título | Junta |
| Vários avisos do mesmo pacote | Viram um achado, porque uma atualização resolve todos |
| Mesma linha, defeitos diferentes | Mantém os dois e marca o par para o verificador ler o código |

A última regra existe porque uma linha pode ter dois defeitos de verdade: na prova técnica, a mesma chamada tinha injeção de comando **e** falta de limite de tempo.

As ferramentas externas são lidas pelo formato SARIF, que todas exportam. Do `claude-security` lemos o JSONL, porque o SARIF dele não distingue crítico de alto.

## Relatório

1. **Resumo:** o que é o projeto, o veredito em três linhas e o que corrigir primeiro
2. **Quadro dos pilares:** situação e quantidade de achados
3. **Achados:** por severidade, com local, motivo e correção
4. **Pontos fortes:** o que preservar, também com evidência
5. **Cobertura:** lido, amostrado, não avaliado e ferramentas ausentes
6. **Identificação:** data, commit, profundidade e versões

## Onde o relatório é gravado

1. **Projeto com Git:** procura pasta de anotações existente e ignorada, começando por `.docs`. Pastas de dependências, build e cache não servem, porque são apagadas.
2. **Não há pasta assim:** propõe criar `.docs/` com um `.gitignore` interno contendo `*`. A pasta ignora a si mesma, sem alterar nenhum arquivo versionado do projeto.
3. **`.docs` existe e é versionada:** não usa. Propõe outro nome.
4. **URL:** a mesma regra na pasta em que a pessoa está, em subpasta com o nome do repositório.
5. **Pasta sem Git:** cria `.docs/` do mesmo jeito, para já nascer protegida.

**Antes** de gravar, confere com o Git que o arquivo será ignorado. Se não for, nada chega ao disco.

**`SCRATCHPAD.md` já existente:** a parte do plugin fica entre marcadores próprios, e só ela é atualizada.

## Núcleo e adaptadores

O Veteran Audit serve para qualquer IA que leia arquivos e rode comandos. O que é comum fica no núcleo; o que muda de uma ferramenta para outra fica no adaptador.

| Assunto | Núcleo | `claude-code` | `any` |
|---|---|---|---|
| Modelo de cada auditor | Pede um nível: leve, médio, forte ou o mais forte | Haiku, Sonnet, Opus e Fable | A ferramenta escolhe, se puder |
| Auditores | Um arquivo de tarefa com tudo o que é preciso | Agentes do plugin, em paralelo | Subagentes ou a própria sessão, um por vez |
| Entrega da resposta | Mesmo JSON, mesma conferência | O hook salva sozinho | O agente grava o arquivo e chama `check` |
| Ler só o projeto | Pedido nas instruções | Imposto por hook | Só pedido, e o relatório avisa |
| `claude-security` | Não conhece | Só se a pessoa pedir pelo nome | Não existe |

A pasta `skills/audit/` segue o padrão aberto Agent Skills e funciona sozinha quando copiada.

Para modelo local ou com pouco contexto, `--small` divide a mesma quantidade de código em tarefas menores.

## Qualquer linguagem

O inventário reconhece código por exclusão: todo texto que não é documento, dado, configuração ou chave conta como código. Assim entram as linguagens antigas, as novas e as que ainda não existem. Arquivos sem extensão, comuns em mainframe, são reconhecidos pelo conteúdo. Projetos com linguagens antigas recebem uma lista extra (`checklists/legacy.md`).

As ferramentas externas não cobrem todas as linguagens. Onde não cobrem, a avaliação depende só da leitura.

## Estrutura

```text
.claude-plugin/     manifesto do Claude Code
agents/, hooks/     adaptador do Claude Code
skills/audit/       o núcleo, que funciona sozinho
  SKILL.md          o roteiro
  adapters/         como cada ferramenta pergunta, inicia auditores e entrega respostas
  instructions/     o que o auditor e o verificador devem fazer
  checklists/       o que procurar em cada grupo de pilares
  bin/              o programa pronto para rodar, uma pasta para cada sistema
  settings/         configuração das ferramentas externas
src/                o programa, em Rust: steps.rs (etapas), hooks/, contracts.rs (formato dos dados) e um módulo por assunto
samples/            projetos com defeitos plantados e um bem feito
tests/              testes do programa
```

Um comando só, com argumentos, em vez de um comando por pilar.
