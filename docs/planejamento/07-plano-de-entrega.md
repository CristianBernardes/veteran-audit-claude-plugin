# 7. Plano de entrega

Cada fase termina funcionando, testada e aprovada pelo Cristian antes da próxima.

| Fase | Entrega | Pronta quando |
|---|---|---|
| 0. Planejamento | Estes documentos | O Cristian aprovar |
| 1. Provas técnicas | Respostas às dúvidas abaixo | Cada uma tiver teste e resultado anotado |
| 2. Base sem modelo | Preparar, inventariar, consolidar, proteger | Testes passando, inclusive as armadilhas |
| 3. Auditoria | Comando, auditores, verificador e relatório | Avaliar um projeto local e um por URL, do início ao fim |
| 4. Calibragem | Medir acertos, alarmes falsos e tokens; ajustar modelos | Resultados anotados, bons ou ruins |
| 5. Publicação | READMEs, licença MIT, repositório público, artigo | Instalação limpa seguindo só o README |

## Provas técnicas (fase 1)

1. O nosso comando consegue iniciar o `claude-security` e seguir com os pilares ao mesmo tempo?
2. Ele avalia uma pasta temporária fora daquela em que a sessão começou? Se não, o que oferecemos para URL?
3. Os agentes iniciados sem `CLAUDE.md` ignoram também os que estão em subpastas do alvo?
4. O que acontece quando a conta não tem acesso a um dos modelos?

## Testes

- **Scripts:** testes unitários do que causa dano real: validação de URL, escolha da pasta, mascaramento de segredo, conferência de linha, preservação do texto da pessoa.
- **Projetos plantados:** pequenos, em linguagens diferentes, com defeitos conhecidos. Um deles é bem feito, para medir alarme falso.
- **Armadilhas:** repositório com hook, atalho para fora e texto tentando comandar o modelo.
- **Projetos reais:** só depois, e nenhum resultado de terceiros é publicado.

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

**Proposta:** Python 3.9 ou mais novo, só com a biblioteca padrão. É o mesmo requisito do `claude-security`, então quem usa os dois instala uma coisa só. Serve nos três sistemas e não exige compilar nem baixar pacotes.

**Alternativas:** Node acrescentaria um segundo requisito; shell não atende bem o Windows; Go ou Rust exigiriam distribuir binários.

## Decisões pendentes do Cristian

1. **Nome.** "Veteran Audit" é provisório. "Greybeard", "Prumo" e "Plumbline" já têm projetos parecidos no GitHub.
2. **Escopo da primeira versão:** os itens marcados com **D**.
3. **Linguagem:** Python.
4. **Planejamento público?** Publicar estes documentos mostra o método de trabalho.
