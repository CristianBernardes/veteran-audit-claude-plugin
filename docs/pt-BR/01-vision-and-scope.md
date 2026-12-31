# 1. Visão e escopo

## O problema

Quem recebe um projeto (herdado, comprado, de um colega ou próprio) precisa responder: **posso confiar neste código, e por onde começo a arrumar?**

Hoje a resposta está espalhada. Uma ferramenta procura senhas, outra dependências vulneráveis, outra revisa SOLID, outra revisa só o que mudou. Cada uma tem seu formato, e nenhuma diz o que fazer primeiro.

## A proposta

Um comando avalia o projeto inteiro pelos pilares de engenharia e pela segurança, e entrega **um** documento curto: o que está errado, onde, por que importa e o que corrigir primeiro.

## Para quem

| Perfil | O que quer |
|---|---|
| Dev que herdou um sistema | Entender os riscos antes de mexer |
| Líder técnico | Priorizar dívida técnica com evidência |
| Dono de projeto pequeno | Saber se há algo grave, em linguagem clara |
| Quem vai adotar uma biblioteca aberta | Avaliar o repositório pela URL antes de depender dele |

## O que já existe e como nos encaixamos

Não reinventamos a roda: chamamos o que é bom e juntamos os resultados.

| Já existe | O que faz bem | Como usamos |
|---|---|---|
| `claude-security`, plugin oficial da Anthropic | Busca profunda de vulnerabilidades, com verificação independente | Parceiro opcional, só quando a pessoa pede |
| Gitleaks, Semgrep, OSV-Scanner, Trivy | Segredos, padrões inseguros, dependências, contêineres | Rodam se instalados; se não, sugerimos instalar |
| Plugins de revisão (SOLID, DRY, arquitetura) | Cada um cobre uma parte dos pilares | Inspiração de ideia, sem copiar código nem texto |

**Nosso diferencial:** qualidade e segurança no mesmo relatório, projeto local ou por URL de qualquer servidor Git, no idioma da pessoa, com prioridade clara e gasto de tokens controlado.

A licença do `claude-security` é proprietária. Podemos chamá-lo e ler o resultado, mas **não** copiar, adaptar nem redistribuir nenhuma parte dele. O README deve dizer que não temos vínculo com a Anthropic.

## Fora do escopo

- Corrigir o código. O plugin avalia e recomenda; a decisão é do dono.
- Executar o projeto avaliado, instalar as dependências dele ou atacar sistema no ar.
- Garantir que um projeto é seguro. Ausência de achado não é prova de segurança.
- Nota de 0 a 100. Modelos variam entre execuções, e um número exato passaria uma precisão que não existe.
- Integração com CI, painel web e comentários em pull request. Podem vir depois, se alguém pedir.

## Como saberemos que deu certo

1. Encontra os defeitos plantados nos projetos de teste, sem inventar outros.
2. Todo achado aponta arquivo e linha que existem.
3. O relatório nunca aparece no `git status` do projeto avaliado.
4. Alguém que nunca viu o plugin instala e recebe o primeiro relatório só com o README.
