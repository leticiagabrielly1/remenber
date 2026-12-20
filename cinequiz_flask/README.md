# Remember Streaming

Plataforma de filmes e séries no estilo streaming, feita com **Python, Flask, SQLite, HTML5, CSS3 e JavaScript** puros (sem React, sem Node). É a evolução do **Remember** que você já tinha: mantém o nome, os dados, o painel administrativo, o quiz, o chat e a acessibilidade, e acrescenta perfis, player completo, recomendações, administração avançada e migrações seguras.

| Documento | Para que serve |
|---|---|
| [docs/ANALISE_E_PLANO.md](docs/ANALISE_E_PLANO.md) | O que encontrei no projeto original (inclusive um erro que derrubava a página inicial) e o plano seguido |
| [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md) | Lista de tudo o que foi implementado |
| [docs/RELATORIO_DE_TESTES.md](docs/RELATORIO_DE_TESTES.md) | O que foi testado, como e o que ainda não foi |

## 1. Instalação

Precisa de **Python 3.10 ou mais novo** (testado em 3.10, 3.11, 3.12 e 3.13). Dentro da pasta do projeto:

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python configurar_env.py
python app.py
```

Se o PowerShell recusar o `Activate.ps1`, rode antes `Set-ExecutionPolicy -Scope Process Bypass`.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python configurar_env.py
python app.py
```

Abra **http://127.0.0.1:5000**. O painel fica em **http://127.0.0.1:5000/admin/login**.

`configurar_env.py` pergunta o e-mail e a senha do administrador e cria o arquivo `.env` com uma chave secreta aleatória (a senha não é guardada, só o hash).

### Você já usava o Remember? Traga seu `.env` e seu banco

* **`.env`:** copie o `.env` do projeto antigo para esta pasta e pule o `configurar_env.py`. Os nomes das variáveis são os mesmos (`SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD_HASH`, `COOKIE_SECURE`, `FLASK_DEBUG`, `PORT`, `SEED_DEMO`, `VLIBRAS`).
* **Banco:** copie o `cinequiz.db` do projeto antigo para esta pasta **antes de iniciar pela primeira vez**. O Remember faz um backup em `backups/` e converte o banco sozinho: usuários e senhas continuam valendo, cada conta ganha um perfil com os favoritos, o histórico e as avaliações de antes, e os filmes e séries cadastrados por você aparecem no painel.

## 2. Primeiros passos

1. Abra o site, clique em **Criar conta**, cadastre-se e escolha ou crie um perfil na tela **"Quem está assistindo?"**.
2. Entre no painel em `/admin/login` com o e-mail e a senha do administrador.
3. Veja o player funcionando na série **A Estação (série de demonstração)**: ela traz vídeos de teste reais (480p e 720p em MP4, um episódio em HLS, legendas em português e inglês).
4. Os 32 filmes de demonstração têm ficha, elenco e trailer, mas **não têm arquivo de vídeo**: o projeto não distribui filmes comerciais. Para ativar um deles, abra **Filmes e séries → Editar** e, no bloco **Vídeos**, envie um MP4 seu ou cole o endereço de um vídeo que você tenha autorização para usar.

## 3. Rodando no VS Code

1. Instale o [Python](https://www.python.org/downloads/) e o [VS Code](https://code.visualstudio.com/) com a extensão **Python** (o VS Code sugere sozinho ao abrir a pasta).
2. **File → Open Folder…** e escolha a pasta do projeto.
3. Abra o terminal (**Terminal → New Terminal**) e rode os comandos da seção 1.
4. Escolha o interpretador: `Ctrl+Shift+P` → **Python: Select Interpreter** → o que está em `.venv`.
5. Para iniciar, use `python app.py` no terminal, ou **Run and Debug (F5) → "Remember (Flask, modo desenvolvimento)"**, que ativa o recarregamento automático e permite pontos de parada. Segure `Ctrl` e clique no endereço que aparece no terminal. Use o seu navegador (Chrome, Edge ou Firefox): o *Simple Browser* do VS Code costuma bloquear cookies, e sem cookies o login não funciona.
6. Para os testes: `python -m unittest discover -s tests -v` ou **F5 → "Testes automatizados"**.

## 4. Rodando no GitHub Codespaces

1. Envie o projeto para um repositório seu no GitHub. O `.gitignore` já deixa de fora o `.env`, os bancos `.db`, os envios e os backups.
2. No repositório: **Code → Codespaces → Create codespace on main**. A pasta `.devcontainer/` prepara o Python 3.12, instala o `requirements.txt` e deixa o servidor acessível de fora do contêiner (`HOST=0.0.0.0`).
3. No terminal do Codespace:
   ```bash
   python configurar_env.py
   python app.py
   ```
4. O Codespaces mostra um aviso com **Open in Browser** (porta 5000). Se perder o aviso, abra a aba **Ports** e clique no globo da porta 5000. Para o painel, acrescente `/admin/login` ao endereço.
5. Alternativa ao `.env`: cadastre `SECRET_KEY`, `ADMIN_EMAIL` e `ADMIN_PASSWORD_HASH` em **Settings → Secrets and variables → Codespaces** (gere o hash com `python gerar_hash.py`).
6. O banco (`cinequiz.db`) e os envios ficam no disco do Codespace. Se for apagá-lo, baixe antes uma cópia pelo painel (**Configurações → Backup**).
7. Mantenha a porta **privada** (padrão). Se a deixar pública, qualquer pessoa com o link verá o site.

Sem SMTP configurado, o link de confirmação de e-mail e o código de recuperação de senha **aparecem no terminal** do Codespace (ou do seu computador), dentro de um bloco `E-MAIL LOCAL`.

## 5. Configuração (`.env`)

Veja o `.env.example`, comentado linha a linha. Resumo:

| Variável | Padrão | Para que serve |
|---|---|---|
| `SECRET_KEY` | (vazio) | Assina os cookies. **Obrigatória em produção.** |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD_HASH` | (vazio) | Administrador principal (hash via `gerar_hash.py`) |
| `HOST`, `PORT` | `127.0.0.1`, `5000` | Onde o servidor escuta |
| `FLASK_DEBUG` | `0` | `1` só em desenvolvimento |
| `FLASK_ENV` | (vazio) | `production` recusa iniciar sem `SECRET_KEY` |
| `COOKIE_SECURE` | `0` | `1` quando o site usa HTTPS |
| `TRUST_PROXY` | `0` | `1` atrás de Nginx, Render, Railway etc. |
| `SEED_DEMO` | `1` | Cria filmes e série de demonstração na primeira execução |
| `CINEQUIZ_DB`, `MEDIA_DIR`, `BACKUP_DIR` | `cinequiz.db`, `media`, `backups` | Onde ficam banco, vídeos/legendas e backups |
| `MAX_VIDEO_MB` | `1024` | Limite de upload de vídeo (só administradores) |
| `VLIBRAS` | `1` | Widget de Libras (precisa de internet) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | (vazio) | E-mail de verdade. Com Gmail use uma "senha de app" |

## 6. Guia rápido do administrador

Menu do painel: **Dashboard · Filmes e séries · Categorias · Página inicial · Usuários · Configurações · Registros**.

* **Novo filme:** Filmes e séries → *+ Novo filme* → preencha e escolha *Publicar* ou *Salvar rascunho*. Depois de salvar, o bloco **Vídeos** permite enviar arquivos MP4/WebM ou cadastrar URLs autorizadas (MP4 ou HLS `.m3u8`), uma por qualidade (480p, 720p, 1080p, 1440p, 4K) e por áudio, e o bloco de **legendas** aceita `.vtt` e `.srt`. **O player só oferece as qualidades que você cadastrou.**
* **Séries:** *+ Nova série* → *Temporadas* → *Episódios* (sinopse, duração, miniatura, vídeos, início e fim da introdução em segundos para o botão "Pular introdução"). Dá para reordenar, publicar e despublicar temporadas e episódios.
* **Destaques e página inicial:** o botão **Destacar** da lista de conteúdos (o título ganha uma ★) coloca-o no banner principal; **Tirar destaque** desfaz. Em *Página inicial* você cria, oculta e reordena seções, monta seções manuais e cadastra banners promocionais.
* **Usuários:** busca, consulta de perfis, histórico e curtidos, bloquear, desbloquear, excluir. Só o administrador principal (o do `.env`) atribui os papéis *Administrador* e *Editor*.
* **Configurações:** nome e slogan, logotipo, aviso aos usuários, cadastro aberto ou fechado, **modo de manutenção** (o público vê um aviso; o painel continua acessível) e **backup do banco** (criar, listar, baixar).
* **Registros:** quem fez o quê, em qual item, de qual IP e quando.

## 7. Banco de dados, migrações e backups

* O esquema é versionado na tabela `schema_migrations` (1 = esquema original, 2 = streaming, 3 = dados). As migrações rodam sozinhas ao iniciar, não repetem trabalho e **nunca apagam** as tabelas antigas.
* Antes de migrar um banco que já tem dados, é criado um backup em `backups/` (guarda os 20 mais recentes). Backups manuais ficam no painel.
* Para voltar atrás, feche o servidor, troque `cinequiz.db` por uma cópia de `backups/` e reabra.

## 8. Testes

```bash
python -m unittest discover -s tests -v
```

São 57 testes (cerca de 15 segundos) que usam um banco temporário e não alteram seus dados. Detalhes em [docs/RELATORIO_DE_TESTES.md](docs/RELATORIO_DE_TESTES.md).

## 9. Produção

```bash
gunicorn app:app          # o Procfile já faz isso
```

Antes de publicar: defina `SECRET_KEY` forte, `FLASK_ENV=production`, `FLASK_DEBUG=0`, `COOKIE_SECURE=1` (com HTTPS) e `TRUST_PROXY=1` se houver proxy reverso. Configure SMTP. Faça backup do banco com regularidade.

## 10. Segurança

* Senhas com hash, CSRF em todo POST, SQL sempre parametrizado, HTML escapado, uploads validados pelo conteúdo e com limite de tamanho, cabeçalhos de segurança, rotas privadas e administrativas protegidas, registro de ações administrativas.
* **Nunca envie o `.env` ao GitHub.** Atenção: no projeto que você mandou, o `.env.example` era uma cópia do `.env` com a chave secreta e o hash da senha reais. Aqui o `.env.example` está sem segredos. **Se aquele projeto já esteve em um repositório público ou compartilhado, troque a `SECRET_KEY` e a senha do administrador** (`python gerar_hash.py`).

## 11. Limitações conhecidas

* O limite de tentativas de login fica **na memória do processo**: com vários *workers* do gunicorn cada um conta separado. Para produção séria, use um armazenamento compartilhado (Redis).
* Sem SMTP, nenhum e-mail é enviado; link e código aparecem no terminal.
* Pôsteres dos filmes de demonstração, trailers, o widget VLibras e a fonte do `style.css` vêm de sites externos (YouTube, VLibras, Google Fonts) e **exigem internet**. Sem eles o site funciona, com um fundo em degradê no lugar das imagens.
* A troca de áudio é entre **fontes de vídeo cadastradas** (cada uma com idioma e tipo), não entre faixas dentro de um mesmo arquivo.
* Os testes de qualidade usaram arquivos de 480p e 720p e HLS. O sistema aceita 1080p, 1440p e 4K, mas eles só aparecem quando você cadastra os arquivos.
* O chat atualiza por consulta periódica (cerca de 4 s), não por WebSocket.
* SQLite atende bem uma turma ou demonstração; para muito tráfego simultâneo considere PostgreSQL.

## 12. Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `python` não é reconhecido | No Windows use `py` no lugar de `python`, ou reinstale marcando *Add Python to PATH* |
| Não consigo entrar no painel | Confira `ADMIN_EMAIL` e `ADMIN_PASSWORD_HASH` no `.env` (o hash vai entre aspas simples). Sem eles a tela de login avisa que o administrador principal não está configurado |
| "Muitas tentativas" no login | Aguarde 10 minutos ou reinicie o servidor |
| O código de recuperação não chega | Sem SMTP ele aparece no terminal do servidor, no bloco `E-MAIL LOCAL` |
| Login não "fica" ao usar `COOKIE_SECURE=1` em `http://` | Cookie seguro só trafega em HTTPS; use `COOKIE_SECURE=0` localmente |
| Vídeo enviado não toca | Use MP4 com H.264/AAC (ou WebM). O player mostra o erro do navegador; confira o formato no painel |
| Upload recusado | Imagens até 4 MB (PNG, JPG, WEBP); vídeos até `MAX_VIDEO_MB`; o tipo é checado pelo conteúdo do arquivo |
| Porta 5000 ocupada | Defina `PORT=5001` no `.env` |
| O navegador diz que não consegue conectar | O servidor só responde enquanto o terminal onde você rodou `python app.py` continua aberto (sem `Ctrl+C`). Confira se o terminal mostra `Running on http://127.0.0.1:5000` e abra exatamente esse endereço. No Codespaces use a aba **Ports** |
| A página fica preta ou presa na tela de abertura | Atualize com `Ctrl+F5`. O site não depende de internet para abrir (as fontes carregam em segundo plano), mas **visualizadores embutidos** (como o *Simple Browser* do VS Code) podem bloquear cookies e armazenamento: abra o endereço no Chrome, Edge ou Firefox |

## 13. Estrutura

```
app.py                  entrada: python app.py | flask run | gunicorn app:app
configurar_env.py       cria o .env em um passo      gerar_hash.py  gera o hash da senha
remember/               aplicação (auth, profiles, browse, player, library, social, admin/…)
templates/  static/     páginas, CSS, JavaScript e uploads
media/demo/             vídeos de teste da série de demonstração (gerados com ffmpeg)
tests/  docs/  tools/   testes, documentação e o script que gera os vídeos de teste
.devcontainer/  .vscode/   configuração do GitHub Codespaces e do VS Code
```
