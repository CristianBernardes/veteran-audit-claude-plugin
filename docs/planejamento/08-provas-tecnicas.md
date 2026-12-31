# 8. Provas técnicas (fase 1)

Feitas em 31/12/2026, no Linux, com Claude Code 2.1.358, Git 2.43.0 e `claude-security` 0.13.1, em projetos de mentira.

| # | Pergunta | Situação |
|---|---|---|
| 1 | Nosso comando inicia o `claude-security` e segue com os pilares? | **Em parte.** Inicia, e o auditor de pilares trabalhou em segundo plano. Falta uma varredura completa |
| 2 | Ele avalia pasta fora da sessão? | **Em parte.** A receita prevê isso, e o script exige a aprovação da pessoa. Falta uma varredura completa |
| 3 | `omitClaudeMd` ignora os `CLAUDE.md` das subpastas? | **Não**, segundo a documentação. O teste prático foi inconclusivo |
| 4 | O que ocorre sem acesso a um modelo? | **Respondida.** Depende do motivo do bloqueio |

## 1. Rodar junto com o `claude-security`

- A nossa skill conseguiu iniciar um auditor em segundo plano e chamar a skill dele em seguida.
- Ele **recusou a confirmação de custo escrita pela nossa skill**. Só aceita a da pessoa. Correto, e não vamos contornar: haverá duas confirmações, a nossa e a dele.
- Ele exige o recurso *Dynamic workflows*, que não estava disponível no teste. Sem isso, a varredura não começa.
- A receita mantém a sessão esperando até a varredura acabar. Por isso os nossos auditores precisam começar **antes** de chamá-lo.

## 2. Alvo fora da pasta da sessão

- O script dele recusou o alvo externo e pediu a aprovação da pessoa para continuar.
- O relatório dele fica na pasta onde a sessão começou, em diretório que ignora a si mesmo. Atende à RN04.

## 3. Instruções do projeto avaliado

- O planejamento supunha que `omitClaudeMd` bastava. **Estava errado:** a documentação diz que o `CLAUDE.md` de uma subpasta ainda é carregado quando o agente lê arquivos dela.
- No teste, nenhum agente viu as instruções plantadas, mas o controle, que deveria vê-las, também não viu. O teste não prova nada.
- **Decisão:** confiar na documentação, que é o caso pior. A cópia baixada por URL fica fora da pasta da sessão, onde esse carregamento não se aplica. No projeto local, o risco existe e será declarado.

## 4. Modelo indisponível

| Motivo | O que aconteceu |
|---|---|
| Bloqueado por `availableModels` | O agente rodou no modelo da sessão, sem falhar |
| Conta sem crédito para o modelo (Fable) | O agente **falhou**, sem troca automática |

**Decisão:** se o agente falhar por limite, repetir uma vez no `opus`. Se falhar de novo, vira lacuna declarada. O Fable nunca é obrigatório.

## Extra: baixar repositório com segurança

| Teste | Resultado |
|---|---|
| Hook do modelo de repositório da pessoa | Rodou no controle; não rodou com `core.hooksPath=/dev/null` |
| Atalho para `/etc/passwd` | Virou arquivo de texto comum com `core.symlinks=false` |
| Endereços `file://` e `ext::` | Recusados com `GIT_ALLOW_PROTOCOL=https` |
| Repositório inexistente | Falhou sem ficar esperando senha |
| GitHub e GitLab | Baixados com a configuração limpa. No Codeberg e no Bitbucket, só a consulta foi testada |
| `.docs/` com `.gitignore` interno `*` | Não apareceu no `git status` nem entrou com `git add -A` |

**Problema encontrado:** quem configura o Git para trocar HTTPS por SSH (`insteadOf`) teria até repositório público bloqueado. **Decisão:** a primeira tentativa ignora a configuração da pessoa. Se falhar, o plugin pergunta se o repositório é privado e só então usa a configuração e a credencial dela.
