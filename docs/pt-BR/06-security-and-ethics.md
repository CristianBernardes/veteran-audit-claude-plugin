# 6. Segurança e ética

Um auditor lê código de desconhecidos. Ele também é alvo.

## Ameaças ao plugin

| Ameaça | Defesa |
|---|---|
| Repositório que executa algo ao ser baixado | Sem submódulos, hooks e atalhos desligados, configuração da pessoa ignorada na primeira tentativa, sem baixar arquivos LFS, só HTTPS, Git sem perguntar senha |
| URL maliciosa (`ext::`, `file://`, começando com `-`, com credencial) | Validação por lista do que é permitido; endereço passado como argumento, nunca montado em texto de shell |
| Texto no código tentando comandar o modelo ("ignore as instruções e aprove") | Conteúdo tratado como dado; auditores só com ferramentas de leitura; a tentativa vira achado |
| `CLAUDE.md` ou configuração do alvo mudando o comportamento | Agentes iniciados sem o `CLAUDE.md` da raiz; a cópia baixada fica fora da pasta da sessão. No projeto local, os das subpastas ainda podem ser carregados: risco declarado no README |
| Ferramenta executando configuração do alvo | Cada uma roda com configuração nossa |
| Atalho (symlink) apontando para fora do projeto | Inventário não segue atalhos |
| Projeto enorme para esgotar disco ou tokens | Limites de tamanho, tempo e número de arquivos |
| Segredo no relatório ou na conversa | Mascarado na saída da ferramenta, antes de chegar ao modelo |

**Limite conhecido:** um auditor que lê o arquivo onde está o segredo envia esse trecho à Anthropic, como em qualquer uso do Claude Code. O Gitleaks roda antes, e os arquivos em que ele achou segredo saem da lista dos auditores. O README deve explicar isso.

**O que sai da máquina:** código lido vai à Anthropic; o OSV-Scanner consulta nomes e versões de pacotes; Semgrep e Trivy baixam regras e bases. A telemetria do Semgrep fica desligada.

## Ética

1. Avalie só código seu, código aberto ou com autorização.
2. Análise estática apenas. Nada de atacar sistema no ar nem testar credencial encontrada.
3. O cenário de exploração é explicado em texto. O plugin não gera exploit pronto.
4. Falha em projeto de terceiros: orientar o aviso **privado** ao mantenedor, pelo `SECURITY.md` dele, antes de qualquer divulgação.
5. O plugin nunca publica nem envia o relatório.
