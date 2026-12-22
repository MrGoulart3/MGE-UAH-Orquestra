# Before pushing to a public repository / Antes de enviar a um repositório público

**EN.** A green CI is not a privacy certificate: the scanner only reads the text of the current checkout. Before any push, locally:

1. Keep a private denylist (one term per line: host names, real names, project names) **outside** Git and run
   `SCAN_DENYLIST=/path/to/denylist python3 .github/scripts/scan_sensitive.py`. If the path is set but the file is missing, the scanner fails on purpose.
2. Scan the whole range that would be published, not only the final tree:
   `git log -p origin/main..HEAD`, `git log --format=fuller origin/main..HEAD` (author, committer, trailers) and
   `git diff --check origin/main...HEAD`; grep these outputs for the denylist terms. Removed lines in old commits stay public.
3. Look at binaries (images, PDFs) and at file names; the scanner skips non-text files.
4. Run `python3 .github/scripts/check.py` with a home directory outside `/tmp`.
5. Pushing is a human decision.

**PT.** CI verde não certifica privacidade: o scanner lê só o texto do checkout atual. Antes de qualquer envio, localmente:

1. Mantenha uma denylist privada (um termo por linha: hostnames, nomes reais, nomes de projeto) **fora** do Git e rode
   `SCAN_DENYLIST=/caminho/denylist python3 .github/scripts/scan_sensitive.py`. Se o caminho for informado e o arquivo não existir, o scanner falha de propósito.
2. Varra todo o intervalo que será publicado, não só a árvore final: `git log -p origin/main..HEAD`,
   `git log --format=fuller origin/main..HEAD` (autor, committer, trailers) e `git diff --check origin/main...HEAD`; procure os termos da denylist nessas saídas. Linhas removidas em commits antigos continuam públicas.
3. Confira binários (imagens, PDFs) e nomes de arquivo; o scanner ignora o que não é texto.
4. Rode `python3 .github/scripts/check.py` com um diretório pessoal fora de `/tmp`.
5. O envio é decisão humana.
