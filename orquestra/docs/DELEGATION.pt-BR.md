# Delegação a executores

[English](DELEGATION.md)

O agente que planeja escreve um **brief** curto; um **executor** mais barato faz; o planejador confere.
Ferramentas: `bin/delegar`, `delegate/delegate.py`, `bin/qual_agente` (qual faixa usar).

```sh
cp orquestra/delegate/delegate.example.json ~/.config/mge-orchestra/delegate.json   # edite os executores
export PATH="$PWD/orquestra/bin:$PATH"
EXECUTOR=claude-cli
delegar "$EXECUTOR" brief.md --funcao "rótulo curto"
```

Cada execução cria `.delegacoes/<id>/` na pasta de trabalho com `brief.md`, `saida-<executor>.txt` e `meta.json`
(`.delegacoes/` está no `.gitignore` deste repo; faça o mesmo no seu).

## Salvaguardas (parciais)

> O executor roda **com os privilégios do seu usuário**: o atalho do `git` e o texto do prompt reduzem acidentes, mas não são um sandbox nem uma garantia contra um agente que queira contorná-los (outro binário, outro caminho, credenciais já no ambiente).

| Regra | Como |
| --- | --- |
| Push barrado (parcial) | um `git` gerado no `PATH` recusa o subcomando `push` (saída 77); não vale para outros binários ou caminhos |
| Commit exige autorização (prompt) | `--commit` pede `--autorizado "<quem> <data> <escopo>"`; a restrição a commit local é uma instrução ao agente |
| Escrita em cluster exige autorização (prompt) | `--clusters escrita` pede `--autorizado`; "sem acesso" é instrução, não bloqueio de rede |
| Parável | crie `<pasta da execução>/PARAR` (saída 126); PARAR, vigia de atividade e teto são **terminais**: não acionam o `fallback` e todo o grupo de processos é encerrado |
| Sem execução travada | vigia de atividade (`idle_seconds`, saída 125) e teto (`max_seconds`, padrão 2 h, saída 124) |
| Sem cota | se a saída casar `no_quota_patterns`, roda o `fallback` do executor |

O shim é uma proteção parcial, não um sandbox: combine com os hooks de `orquestra/hooks/guard.py`.

**Isolamento recomendado:** rode o executor em outro usuário do sistema ou em contêiner **sem credenciais de push** (sem chaves SSH, sem tokens do `gh`), com rede restrita aos provedores que você autorizou e ambiente mínimo. Cada executor envia o brief ao provedor dele; autorize isso antes.
**Briefs e logs** podem conter dados sensíveis: use `--state-dir` (ou `DELEGATE_STATE_DIR`, ou `state_dir` no JSON) para guardá-los fora do checkout. As pastas são criadas com 0700 e os arquivos com 0600. O prompt enviado é limitado a 1 MB.
Executores são comandos simples em JSON; use `CLAUDE_CONFIG_DIR` em `env` para uma segunda conta Claude.
Nunca compre créditos nem aceite excedente para concluir uma delegação; espere ou pergunte ao humano.

## Escolher a faixa

`bin/qual_agente <uso_semanal_pct> <dias_restantes> [--inedito]` imprime `FREE`, `CHEAP`, `PREMIUM` ou `WAIT`
com `limite_hoje = u0 + (100 - u0) / dias_restantes`. Mapeie as faixas para seus executores.

Testes: `python3 -m unittest discover -s orquestra/tests -p test_delegate.py` (executores falsos, offline).
