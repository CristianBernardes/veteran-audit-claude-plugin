<p align="center"><img src="assets/logo.jpg" width="480" alt="Veteran Audit: os anéis de um tronco sob uma lupa, com um ponto marcado"></p>

<h1 align="center">Veteran Audit</h1>

<p align="center"><b>Posso confiar neste código, e por onde começo a arrumar?</b></p>

<p align="center"><a href="README.md">English</a> · Português · <a href="README.es.md">Español</a></p>

São 20 anos construindo software, em várias linguagens e quase sempre com o prazo falando mais alto que a qualidade. Eles me ensinaram que abrir mão da qualidade também entrega. Mas desse jeito qualquer um entrega, e a conta fica para quem vem depois.

Também me ensinaram que arquitetura de verdade não se faz só com IA. A IA lê rápido e não se cansa. Saber o que importa, o que pode esperar e o que vai quebrar vem da carreira.

O Veteran Audit junta as duas coisas. É um plugin do Claude Code que avalia um projeto inteiro, em qualquer linguagem, com critérios aprendidos na prática. Ele escreve um relatório curto: o que está errado, em que linha, por que importa e o que corrigir primeiro.

A árvore guarda nos anéis cada ano que viveu. Código antigo também guarda, e este plugin lê esses anéis.

## Instalação

Você precisa do [Claude Code](https://code.claude.com) e do Git, no Linux x86_64. O programa já vem pronto no plugin, e não há mais nada para instalar.

```text
/plugin marketplace add CristianBernardes/veteran-audit-claude-plugin
/plugin install veteran-audit@cristian-bernardes
```

## Uso

```text
/veteran-audit:audit
/veteran-audit:audit ../outro-projeto
/veteran-audit:audit https://github.com/pallets/itsdangerous quick
```

Ele mostra o que encontrou, pergunta a profundidade e só então gasta tokens. O relatório sai no idioma da conversa e fica em `.docs/SCRATCHPAD.md`, ou numa pasta de anotações que você já tenha. Antes de gravar, ele confere se o Git ignora o arquivo.

| Profundidade | O que faz |
|---|---|
| `quick` | Um auditor nos arquivos principais |
| `standard` | Um auditor por grupo de pilares (recomendada) |
| `deep` | Mais arquivos e uma visão da arquitetura, por várias vezes o custo |

## O que ele avalia

| Grupo | Pilares |
|---|---|
| Arquitetura | SOLID, padrões de projeto, YAGNI, separação de responsabilidades, domínio, consistência |
| Código | Código limpo, DRY, KISS, legibilidade, tipos e contratos, formatação |
| Robustez | Tratamento de erros, performance, dependências, compatibilidade, logs |
| Confiança | Testes, proteção contra regressão, refatoração responsável, documentação, decisões registradas |
| Segurança | Injeção, autorização, segredos, criptografia, configuração, dependências vulneráveis |

Se estiverem instalados, ele também roda [Gitleaks](https://github.com/gitleaks/gitleaks), [Semgrep](https://github.com/semgrep/semgrep), [OSV-Scanner](https://github.com/google/osv-scanner) e [Trivy](https://github.com/aquasecurity/trivy), e junta os resultados. Nada é instalado sem o seu sim.

## Por que dá para conferir

- Todo achado de um auditor cita a linha. Um programa procura esse texto no arquivo e recusa o achado se ele não estiver lá.
- Os achados críticos e altos vão para um segundo agente, que tenta refutá-los.
- O que não foi examinado aparece como lacuna, nunca como bom resultado.
- Não há nota de 0 a 100. Modelos variam entre execuções, e um número prometeria uma precisão que não existe.

## Resultados medidos

Uma rodada de cada, no Linux com o Claude Code, profundidade `standard`, em 01/01/2027, já com a versão em Rust. O custo é o informado pelo Claude Code.

| Projeto | Resultado | Tempo | Custo |
|---|---|---|---|
| [`flawed-shop`](samples/flawed-shop), 17 defeitos plantados | 17 encontrados | 2min13s | US$ 0,75 |
| [`old-payroll`](samples/old-payroll), COBOL e JCL, 11 defeitos plantados | 11 encontrados | 2min20s | US$ 0,76 |
| [`sound-ledger`](samples/sound-ledger), bem escrito | Nenhum achado crítico ou alto, e um defeito real, ainda por corrigir | 1min24s | US$ 0,46 |

Uma rodada anterior no `flawed-shop`, com a versão em Python, achou 16 de 17. Os exemplos são pequenos, e quem plantou os defeitos também escreveu as listas: é um bom sinal, não uma medida de qualidade. Um projeto real custa mais.

## Onde funciona

| Ambiente | Situação |
|---|---|
| Claude Code no Linux | Testado |
| Claude Code no macOS e no Windows | Ainda sem suporte: o programa só está compilado para Linux x86_64 |
| Junto com o `claude-security`, da Anthropic | Opcional, só se você pedir. No nosso teste não terminou em nenhuma das duas contas: numa delas, consumiu o limite de uso inteiro |
| Modelo local, com OpenCode e Ollama | Experimental |
| Outros agentes que leem Agent Skills | Não testados. A pasta `skills/audit` foi feita para funcionar sozinha |

## Sem gastar tokens: modelo local

A auditoria também roda com um modelo no seu computador, pelo [OpenCode](https://opencode.ai) e pelo [Ollama](https://ollama.com). É **experimental**: serve como primeira olhada, nunca como palavra final.

- **Qualidade:** no `flawed-shop`, o Qwen3 Coder 30B achou de 5 a 11 dos 17 defeitos plantados. O Claude Code achou 17. Algumas rodadas terminaram sem relatório.
- **Suas anotações:** em duas rodadas, o modelo escreveu direto em `.docs/SCRATCHPAD.md`, por fora do nosso programa. Se você tem anotações ali, guarde uma cópia.
- **Placa de vídeo:** com 32 GB, o modelo cabe inteiro. Uma RTX 5090 escreveu 264 tokens por segundo num teste curto.
- **Configuração:** temperatura 0,2, contexto de 64 mil tokens e permissão de leitura em `/tmp/veteran-audit-*`.

**Não tem uma placa forte?** Um caderno do [Kaggle](https://www.kaggle.com) é uma opção. Ele oferece duas placas T4 por 30 horas semanais, depois de verificar o telefone. **Não** rodamos nenhuma auditoria lá: o Kaggle recusou as placas porque nossa conta era nova demais. O código avaliado também sairia do seu computador.

## Avaliamos a nós mesmos, e reprovamos

Antes da primeira versão, o Veteran Audit examinou o próprio código e o reprovou em segurança. Depois, o `claude-security`, da Anthropic, também examinou. Ele ficou sem tokens antes do relatório, então recuperamos as 78 suspeitas e conferimos uma a uma.

Duas eram graves, e reproduzimos as duas: um `.git/config` preparado no projeto avaliado podia executar um programa no seu computador, uma vez pelo Git e outra pelo Semgrep. As duas estão corrigidas, cada uma com seu teste. [O que foi corrigido, o que não foi e por quê](docs/pt-BR/07-delivery-plan.md) é público.

## Privacidade e limites

- O código que os auditores leem vai para a Anthropic, como em qualquer uso do Claude Code. Segredos são mascarados no que o plugin imprime, e arquivos em que o Gitleaks acha segredo ficam de fora. **Sem o Gitleaks, um auditor pode ler um arquivo com segredo.**
- O OSV-Scanner envia nomes e versões de pacotes. Semgrep e Trivy baixam regras e bases.
- Ele nunca executa o projeto avaliado, nunca muda o código dele e nunca envia o relatório para lugar nenhum.
- Em projeto local, o Claude Code pode carregar um `CLAUDE.md` de uma subpasta do código avaliado. Para código em que você não confia, use a URL.
- O projeto ainda pode esconder problemas das ferramentas, com arquivos de exclusão ou comentários. O relatório lista os arquivos do Gitleaks e do Semgrep, mas não os comentários que o Trivy obedece.
- Ausência de achado não é prova de segurança.

Avalie só o que é seu, o que é código aberto ou o que você tem permissão para testar. Se achar uma falha no projeto de outra pessoa, avise os mantenedores em particular.

## Desenvolvimento

Precisa do Rust, com o alvo `x86_64-unknown-linux-musl`.

```text
make check
```

O projeto, as decisões e todas as medições, inclusive as ruins, estão em [docs/pt-BR](docs/pt-BR/README.md).

## Autor e licença

Feito por [Cristian Bernardes](https://github.com/CristianBernardes), do Brasil, que trabalha com desenvolvimento de software. [Licença MIT](LICENSE).

Este projeto é independente e não tem vínculo com a Anthropic.
