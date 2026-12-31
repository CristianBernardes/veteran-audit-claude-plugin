# 4. Pilares

Origem: os padrões de qualidade que o Cristian exige nos próprios sistemas, reescritos para valer em qualquer projeto. Regras internas daqueles sistemas ficaram de fora.

## Situação de cada pilar

| Situação | Quando |
|---|---|
| Atende | Foi examinado e não há achado relevante |
| Atende em parte | Há achados localizados |
| Não atende | O problema se repete ou atinge o centro do sistema |
| Não avaliado | Faltou leitura, ferramenta ou contexto; o motivo é informado |

## O que se procura

| Grupo | Pilar | Sinal concreto |
|---|---|---|
| **A. Arquitetura** | SOLID | Classe com motivos de mudança diferentes; regra presa a detalhe de infraestrutura |
| | Padrões de projeto | Padrão sem problema que o justifique, ou problema clássico resolvido no improviso |
| | YAGNI | Abstração com um só uso, opção que ninguém usa |
| | Separação de responsabilidades | Consulta ao banco na tela, regra de negócio no controller |
| | Domínio | A mesma regra de negócio espalhada em vários lugares |
| | Consistência | Duas formas de fazer a mesma coisa sem motivo |
| **B. Código** | Código limpo | Nome que engana, função que faz várias coisas |
| | DRY | Regra duplicada que já divergiu ou vai divergir |
| | KISS | Caminho complicado onde existe um simples |
| | Legibilidade | Função gigante, condição aninhada, número mágico |
| | Tipagem e contratos | `any` indiscriminado, coerção implícita, contrato não respeitado |
| | Formatação | Falta de formatador ou de verificação automática |
| **C. Robustez** | Tratamento de erros | Erro engolido, falha de integração sem tratamento |
| | Performance | N+1, consulta sem limite, trabalho repetido |
| | Dependências | Abandonada, duplicada ou sem uso |
| | Compatibilidade | Versão fora de suporte, quebra de contrato público |
| | Logs e observabilidade | Falha sem rastro, dado sensível no log |
| **D. Confiança** | Testes | Regra crítica sem teste, teste que não verifica nada |
| | Proteção contra regressão | Teste desligado, verificação ignorada no pipeline |
| | Refatoração responsável | Código morto, migração pela metade |
| | Documentação | Instrução de instalação que não bate com o código |
| | Decisões registradas | Código que contraria a decisão escrita |
| **E. Segurança** | Segurança | Injeção, falha de autorização, segredo exposto, criptografia fraca, configuração insegura, dependência vulnerável |

## Severidade

| Nível | Significado |
|---|---|
| Crítica | Explorável agora, ou perda e corrupção de dados |
| Alta | Falha provável em uso real, ou explorável sob condição comum |
| Média | Dificulta manter ou falha em caso específico |
| Baixa | Melhoria localizada |

Pilar de estilo não passa de **média**. Se o problema de estilo causa um defeito comprovado, o achado vai para o pilar do defeito. Isso evita que nome de variável dispute espaço com injeção de SQL.
