# Changelog

## 2026-12-22 (retrabalho)

- Delegation: PARAR, inactivity and hard cap are terminal (no fallback), monotonic deadline from the start, capped stdin, whole process group killed (also after the leader exits), deadline checked before each fallback, briefs/logs 0600 with optional `--state-dir`; docs now call the shim/prompt *partial* safeguards and recommend real isolation.
- Docs: setup steps use `--root`/`cd`, list dependencies and show a hook example that preserves existing `settings.json` entries; `COMO_FUNCIONA.html` reworded and made phone-friendly.
- Scanner fails when `SCAN_DENYLIST` points to a missing file; `docs/PUBLISHING.md` describes the pre-push range scan.

## 2026-12-22

- Add generic delegation to executor agents (`orquestra/delegate/`, `bin/delegar`, `bin/qual_agente`): JSON executor table, push denied by a PATH shim, commit and cluster writes only with `--autorizado` (an operational rule written into the prompt, not an OS-level control), `PARAR` file, inactivity watch and 2 h cap, fallback when out of quota; EN + pt-BR docs and offline tests.
- Add an optional local denylist to the personal-data scanner (`SCAN_DENYLIST`; terms never printed, missing file is ignored).
- Add `docs/COMO_FUNCIONA.html` (one-page lay explanation, pt-BR) and `INSTRUCOES_PARA_O_CLAUDE.md` (step-by-step setup file to hand to your own Claude Code).
- Adicionados / Added (pt-BR): delegação genérica a executores, denylist local no scanner, página didática e arquivo de instruções para o Claude de quem recebe.
- Not included yet / Ainda fora: web portal, night mode, rented-GPU tracking, restart-by-context tools, cluster quota/authorization tools.

## 2026-10-24

- Add configurable credit gates and morning cycle, noninterrupting messages, file-based cluster requests and reservations, session handoffs/restarts, serial night queues, generic delivery and central catalog tools.

## [Unreleased]

### Added / Adicionado
- CI: unittest e sintaxe Python, JavaScript e shell / tests and syntax checks.
- Scanner local de dados pessoais e segredos / local personal data and secret scan.
- Templates bilíngues e Dependabot mensal / bilingual templates and monthly Dependabot.

Apenas preparação local; nenhuma release estável publicada.
Local preparation only; no stable release has been published.
