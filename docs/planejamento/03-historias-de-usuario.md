# 3. Histórias de usuário

## H1. Avaliar meu projeto
**Como** dev que herdou um sistema, **quero** rodar um comando na pasta dele, **para** saber os riscos antes de mexer. *(RF01, RF04, RF07, RF08)*

- **Dado** que estou na pasta do projeto, **quando** rodo o comando, **então** vejo linguagens, tamanho, ferramentas disponíveis e o que será avaliado, antes de qualquer gasto grande.
- **Quando** confirmo, **então** recebo o resumo na conversa e o caminho do relatório.
- **Quando** recuso, **então** nada é gravado.
- **Dado** uma pasta vazia ou sem código, **então** sou avisado e a avaliação não começa.

## H2. Avaliar pela URL
**Como** quem vai adotar uma biblioteca, **quero** informar a URL, **para** avaliá-la sem baixar nada à mão. *(RF02, RF03, RNF01)*

- **Dado** uma URL HTTPS pública, **então** o projeto é baixado para uma pasta temporária, sem submódulos e sem executar nada dele.
- **Dado** um repositório privado, **então** o plugin pergunta antes de usar a configuração e a credencial que já tenho no Git; ele nunca pede token nem senha.
- **Dado** uma URL inválida, com credencial embutida ou de outro protocolo, **então** ela é recusada com o motivo.
- **Dado** o link de uma página do repositório (depois da primeira versão), **então** a branch indicada nele é usada.
- **Ao terminar**, a cópia temporária é apagada, inclusive se houver falha.

## H3. Não vazar o relatório
**Como** dono de repositório fechado, **quero** que o relatório nunca vá para o Git, **para** não entregar meus pontos fracos. *(RF13, RN04, RN05)*

- **Dado** que existe uma pasta de anotações ignorada, como `.docs`, **então** o relatório vai para ela.
- **Dado** que não existe, **então** o plugin propõe criar `.docs/` já protegida e espera meu "sim".
- **Antes** de gravar, o Git confirma que o arquivo será ignorado. Se não for, nada é gravado e eu sou avisado.
- **Dado** que já existe um `SCRATCHPAD.md` meu ali, **então** o texto que escrevi é preservado.

## H4. Funcionar com o que tenho
**Como** usuário de Windows, macOS ou Linux, **quero** saber o que falta e como instalar, **para** ter um resultado melhor sem pesquisar. *(RF05, RF06, RNF05)*

- **Dado** que falta uma ferramenta, **então** vejo para que ela serve e o comando do meu sistema.
- **Quando** não quero instalar, **então** a avaliação segue e o relatório diz o que ficou sem cobertura.

## H5. Confiar nos achados
**Como** líder técnico, **quero** evidência em cada achado, **para** não gastar o time com alarme falso. *(RF09, RF11, RF12, RN01)*

- Todo achado tem arquivo e linha existentes; um script confere antes de gravar.
- Achado crítico ou alto passou por um segundo agente. O que ele refutou não entra na lista.
- O mesmo defeito visto por duas fontes aparece uma vez, com as duas citadas.

## H6. Usar o parceiro de segurança
**Como** usuário do `claude-security`, **quero** que os dois trabalhem juntos, **para** ter um relatório só e não pagar duas vezes. *(RF10)*

- **Dado** que eu não pedi, **então** o plugin não o oferece nem sugere instalar: a auditoria é completa sem ele.
- **Dado** que ele está instalado e eu pedi, **então** sou avisado de que pode consumir o limite de uso inteiro, e ele roda em paralelo com os pilares, e o nosso auditor de segurança não repete a busca.
- **Dado** que ele pede a própria confirmação de custo, **então** quem responde sou eu.
- **Dado** que ele parou antes do fim, **então** o relatório declara que a segurança não foi examinada.
- **Dado** que ele falhou ou parou, **então** o relatório sai com essa lacuna declarada.

## H7. Controlar o gasto
**Como** quem paga pelos tokens, **quero** escolher a profundidade, **para** decidir quanto gastar. *(RF15, RF16, RNF03)*

- Posso escolher rápida, padrão ou profunda, e limitar a uma pasta ou pilar.
- O relatório diz o que foi lido inteiro, o que foi amostrado e o que ficou de fora.

## H8. Ler no meu idioma
**Como** falante de português, espanhol ou outro idioma, **quero** o resultado no idioma da conversa. *(RF14)*

- O relatório sai no idioma em que escrevi. Código, caminhos e identificadores (CWE) não são traduzidos.

## H9. Ver a evolução (depois da primeira versão)
**Como** mantenedor, **quero** comparar com a última avaliação, **para** ver o que melhorou. *(RF17, RF18)*
