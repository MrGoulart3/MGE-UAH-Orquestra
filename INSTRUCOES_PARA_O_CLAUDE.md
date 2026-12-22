<!-- English: instructions a person hands to their own Claude Code so it can set up this orchestration from scratch on their machine. -->
# Instruções para o Claude montar a orquestração

*(English: hand this file to your Claude Code so it builds the orchestration step by step; humans sign off on plans.)*

**Claude, leia este arquivo inteiro antes de agir.**
Objetivo: montar, neste computador, uma orquestração de agentes de IA (vários projetos, regras comuns, delegação barata, travas de crédito) a partir deste repositório. Os detalhes ficam em [docs/MONTAR_ARQUITETURA_CLAUDE.pt-BR.md](docs/MONTAR_ARQUITETURA_CLAUDE.pt-BR.md) e, para leigos, em [docs/COMO_FUNCIONA.html](docs/COMO_FUNCIONA.html); não os repita, siga-os.

## Regras de segurança (valem o tempo todo)
- **Pergunte antes de:** `sudo`, `cron` ou outro agendador, enviar código a um repositório remoto (push), apagar qualquer coisa, mexer em contas ou credenciais, comprar ou aceitar créditos/excedente.
- Nunca baixe e execute um script da internet em um só passo. Baixe, **leia o script inteiro** e só então execute.
- Leia cada script do repositório antes de executá-lo. Em dúvida, rode com `--dry-run` ou `--help`.
- A **aprovação do plano é sempre do humano**: você prepara o plano e o humano executa o comando de aprovação (README, seção "Uso rápido"). Nunca o execute por conta própria.
- Não exiba tokens nem chaves; não grave dado pessoal no repositório. Informe a cada passo o que mudou.

## Passos (cada um termina com uma verificação)
1. **Pré-requisitos.** Linux, Bash, Claude Code, Python 3.12+, git e **PyYAML** (`pip install pyyaml`, usado pelo UAH-lite). Node.js é preciso para `ciclo`/`ciclo_controle` e, na versão 24, para a CI local (`check.py`). herdr é opcional (multiplexador de terminal); Portal e LocalCompute também são opcionais.
   Verifique: `python3 --version` (≥ 3.12), `python3 -c "import yaml"`, `bash --version`, `git --version`, `claude --version`; `node --version` e `herdr --version` só se for usar.
2. **Clonar.** Pergunte onde (sugestão: `~/tools`). `git clone <url-do-repositorio> ~/tools/MGE-UAH-Orquestra`.
   Verifique: `ls ~/tools/MGE-UAH-Orquestra/orquestra/bin` lista as ferramentas.
3. **Variáveis de ambiente.** Copie `orquestra/config.example.sh` para `~/.config/mge-orchestra/config.sh`, ajuste os caminhos com o humano e exporte `ORCHESTRA_CONFIG` apontando para ele (no perfil do shell, após pedir permissão).
   Verifique: `bash -n ~/.config/mge-orchestra/config.sh && . "$ORCHESTRA_CONFIG" && echo "$ORCHESTRA_STATE"` imprime um caminho seu.
4. **UAH-lite por projeto.** Para cada projeto, preencha `project.yaml` (modelo em `orquestra/templates/`) e siga o "Uso rápido" do README: `init`, depois `compile`.
   Use sempre o diretório do projeto de forma explícita (`--root <projeto>`) ou faça `cd <projeto>` antes; sem isso o `compile` responde "BLOQUEADO: project.yaml não encontrado".
   ```bash
   P=~/projetos/meu-projeto   # pasta do projeto, com project.yaml preenchido
   python3 ~/tools/MGE-UAH-Orquestra/uah-lite/skills/uah-init/uah.py --root "$P" init --risk medium --project-id meu-projeto
   python3 "$P/.uah/uah.py" --root "$P" compile
   ```
   Verifique: o `compile` termina sem a palavra BLOQUEADO. Escreva `plan/approved.md` (com "## Escopo" e critério de aceite) e **peça ao humano** o comando de aprovação, que ele roda com o mesmo `--root`: `python3 "$P/.uah/uah.py" --root "$P" approve --by <nome>`.
5. **Guarda global.** Mostre ao humano o trecho que registra `orquestra/hooks/guard.py` em `~/.claude/settings.json` (PreToolUse, matcher `Bash`) e só aplique com o OK dele; guarde uma cópia do arquivo antes. **Preserve o que já existe**: acrescente uma entrada ao array `hooks.PreToolUse`, sem substituir o arquivo. Exemplo (caminho fictício):
   ```json
   {
     "hooks": {
       "PreToolUse": [
         { "matcher": "Bash", "hooks": [ { "type": "command", "command": "python3 /caminho/para/MGE-UAH-Orquestra/orquestra/hooks/guard.py" } ] }
       ]
     }
   }
   ```
   Se `settings.json` já tiver `PreToolUse` ou outras chaves, junte este objeto à lista existente (editor ou `jq`), nunca cole por cima.
   Verifique: `python3 orquestra/hooks/guard.py --test` mostra só linhas `OK`; depois, com o OK do humano, abra uma sessão nova do Claude Code e confirme que o hook aparece em `/hooks`.
6. **Ferramentas no PATH.** Acrescente `orquestra/bin` ao `PATH` no perfil do shell (com permissão), por exemplo `export PATH="$HOME/tools/MGE-UAH-Orquestra/orquestra/bin:$PATH"`.
   Verifique: `command -v modo` e `command -v qual_agente` mostram caminhos dentro do repositório.
7. **Portal (opcional).** É um projeto irmão (MGE-AgentPortal; veja o README). Leia o README dele antes. O token de acesso é gerado **localmente**, fica em `~/.config/<app>/` com permissão 600, nunca no repositório, e nunca é exibido. Suba só em `127.0.0.1`; exposição à internet é decisão do humano.
   Verifique: a página abre em `http://127.0.0.1:<porta>` e o token não aparece em `git status` nem nos logs.
8. **Delegação.** Copie `orquestra/delegate/delegate.example.json` para `~/.config/mge-orchestra/delegate.json` e edite os executores com o humano. Leia [orquestra/docs/DELEGATION.pt-BR.md](orquestra/docs/DELEGATION.pt-BR.md).
   Verifique: `python3 -m unittest discover -s orquestra/tests -p test_delegate.py` termina em `OK`. O envio de código é barrado por um atalho no `PATH` e o commit exige `--autorizado`, mas isso são **salvaguardas parciais**: o executor roda com os seus privilégios. Para isolamento real, use outro usuário ou contêiner sem credenciais de push e com rede restrita, e guarde briefs e logs fora do checkout (`--state-dir`, permissão 0600).
9. **Travas de créditos.** Leia [orquestra/docs/CREDITS.md](orquestra/docs/CREDITS.md) e configure os limiares com o humano. A trava só pausa trabalho; nunca compra nada.
   Verifique: o exemplo de teste do próprio documento roda sem erro.
10. **Validação final.** `python3 .github/scripts/check.py` termina com código 0 e "0 alerta(s)". Relate ao humano o que foi instalado, o que ficou pendente e as decisões que dependem dele.

## Ao terminar
Resuma em até 10 linhas: arquivos alterados, comandos para reproduzir, resultado das verificações. Nada de publicar, enviar ou agendar sem pedir.
