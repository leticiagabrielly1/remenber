# Análise do projeto original e plano de atualização

Este documento cumpre o primeiro pedido do roteiro: **analisar o Remember original, apresentar os problemas encontrados e o plano de atualização** antes de implementar. Tudo abaixo foi conferido executando o código do `Remember_com_login_1.zip`, não só lendo.

## 1. O que o projeto original tinha

| Item | Original |
|---|---|
| Código | `app.py` único (1.392 linhas, 87 funções, 50 rotas), `demo_data.py`, `gerar_hash.py`, 14 testes |
| Banco | SQLite com 12 tabelas: `movies`, `users`, `favorites`, `quiz_results`, `chat_messages`, `reset_codes`, `series`, `seasons`, `episodes`, `rooms`, `watch_history`, `ratings` |
| Área pública | Catálogo por prateleiras, busca (título, gênero, diretor, elenco), filtros, página de filme, série e episódio, quiz com resultado no servidor, 3 salas de chat, cadastro/login/recuperação de senha, favoritos, histórico, acessibilidade (WCAG, VLibras, painel de ajustes) |
| Administração | Login só pelo `.env` (`ADMIN_EMAIL` + `ADMIN_PASSWORD_HASH`), CRUD de filmes, séries, temporadas e episódios, upload de imagens, ativar/desativar usuários, dashboard só com números |
| Visual | `style.css` + `accessibility.css` + `pages.css` (identidade roxa/dourada) |

## 2. Problemas encontrados

Ordenados do mais grave para o menos grave.

1. **A página inicial e o catálogo não abriam (erro 500).** Em `templates/index.html` existe um `{% if not list_title %}` aberto na linha 114 e **nunca fechado** (28 `if` para 27 `endif`). O Jinja recusa o arquivo inteiro: `/` e `/catalogo` respondem 500, e `/filmes`, `/series`, `/minha-lista` e `/historico` usam o mesmo template. Como consequência, **11 dos 14 testes do próprio projeto falhavam** (`FAILED (errors=11)`) logo ao rodar `python -m unittest discover -s tests`. O erro está dentro do próprio zip enviado (conferido pelo conteúdo do arquivo, não por uma cópia minha).
2. **Segredos reais dentro de `.env.example`.** O `.env.example` do zip é byte a byte igual ao `.env`: traz `SECRET_KEY`, e-mail do administrador e hash da senha preenchidos. O `.gitignore` exclui `.env`, mas **não** `.env.example`, então um `git push` publicaria esses valores. *Correção:* o `.env.example` agora é um modelo sem valores secretos (um teste automatizado impede que isso volte a acontecer). *Se o projeto já foi para o GitHub, troque a `SECRET_KEY` e a senha do administrador.*
3. **Os 32 filmes de demonstração ficavam no código, fora do banco** (`demo_data.py`, com `db_id=None`). O administrador não conseguia editar, despublicar, destacar nem categorizar esses filmes, e o catálogo misturava dois espaços de IDs.
4. **Favoritos, histórico e avaliações eram por usuário, não por perfil** (chaves `user_id`). Sem perfis não há recomendações individuais nem progresso independente.
5. **Sem migrações versionadas.** O esquema era `CREATE TABLE IF NOT EXISTS` mais `ALTER TABLE` avulsos; nenhum registro de versão e nenhum backup antes de alterar um banco com dados.
6. **Um arquivo só com tudo** (rotas, SQL, regras de negócio e montagem de páginas em 1.392 linhas): difícil de testar e de manter, e contrário ao pedido de organização em módulos.
7. **Player mínimo.** `<video>` nativo com **uma** URL por filme e **uma** legenda: sem escolha de qualidade ou áudio, sem retomar de onde parou, sem HLS, sem próximo episódio nem pular introdução (o próprio README do projeto listava "seleção de qualidade não").
8. **Administração limitada.** Um único administrador vindo do `.env`, sem papéis, sem registro de ações, sem backup, sem gráficos, sem gestão da página inicial, de categorias, de configurações da plataforma nem de modo de manutenção.
9. **Avaliação sem tela.** O README admitia que havia endpoint e tabela de avaliações, mas nenhum controle na interface.
10. **Identidade visual inconsistente.** O README descrevia um tema vermelho em `static/css/netflix.css`, mas **nenhum template carregava esse arquivo** (arquivo morto). A identidade pedida agora (preto, azul-marinho, azul elétrico, detalhes roxos) não existia.
11. **Login e cadastro só por janela (modal).** `GET /entrar` respondia 405 e qualquer erro voltava para `/?modal=login`; não havia página própria de login, cadastro ou conta.
12. **Limite de tentativas de login na memória do processo.** Já documentado no original; continua assim (veja "Limitações" no README), porque trocar exige um serviço externo (Redis).

## 3. Plano de atualização (e como foi executado)

O plano foi cumprido em etapas, cada uma testada antes da seguinte.

| Etapa | Entrega | Como foi verificado |
|---|---|---|
| 0. Diagnóstico | Problemas acima; congelei o zip original como referência intocada | Testes e rotas do original executados |
| 1. Núcleo | Pacote `remember/` (config, banco, segurança, util), **migrações 1-2-3 com backup automático**, cadastro/login/recuperação/troca de senha, **perfis (até 5)** | Testes de migração (banco novo e banco legado), autenticação, CSRF, perfis |
| 2. Catálogo e home | Home com hero e carrosséis configuráveis, catálogo com filtros, busca inteligente, detalhes, recomendações, minha lista, curtidos, histórico | Testes + navegador real |
| 3. Player e séries | Player próprio (MP4/HLS/URL externa), qualidades só dos arquivos cadastrados, legendas, áudios, retomar, progresso, próximo episódio, pular introdução | Testes + navegador real (22 verificações) |
| 4. Painel administrativo | Dashboard com gráficos, filmes, vídeos, séries, usuários, página inicial, categorias, configurações, registros, backup, papéis | Testes + navegador real (cadastro de filme com upload até a tela do usuário) |
| 5. Acabamento | Identidade visual, responsividade, correções achadas nos testes de navegador, documentação, empacotamento | Varredura de rolagem horizontal em 38 páginas a 390 px, instalação limpa a partir do zip |

## 4. O que foi preservado

* **Rotas:** 49 das 50 rotas do original continuam no mesmo endereço e aceitam os mesmos métodos (incluindo `/filme/<id>`, `/serie/<id>`, `/favorito/<id>`, `/avaliar/<id>`, `/minha-lista`, `/meus-favoritos`, `/historico`, `/sair`, `/quiz`, `/chat`, `/sala/...`, `/admin/estatisticas`). A única troca deliberada: `POST /admin/usuarios/<id>/ativar` virou `POST /admin/usuarios/<id>/bloquear` (só o formulário interno do painel a chama). Os links antigos de janela (`/?modal=login`, `/?modal=register`) redirecionam para as páginas novas.
* **Dados:** usuários (mesmos IDs, nomes, e-mails e **hashes de senha**), filmes e séries cadastrados pelo administrador, temporadas, episódios, favoritos, histórico, avaliações, mensagens de chat, resultados do quiz e salas. Provado com um banco criado pelo **código original** (veja `docs/RELATORIO_DE_TESTES.md`, seção 4): 52 verificações, todas aprovadas.
* **Identidade e recursos:** nome Remember, abertura animada, painel de acessibilidade, VLibras, links de atalho, quiz, chat por salas, `style.css` e `accessibility.css` (carregados, com a nova identidade por cima), `demo_data.py`, `gerar_hash.py`, `Procfile`, nomes de variáveis do `.env`.
* **Início do projeto:** `python app.py`, `flask run` e `gunicorn app:app` continuam sendo os comandos de sempre.

## 5. O que foi substituído (e por quê)

| Original | Agora | Motivo |
|---|---|---|
| `app.py` com tudo | `app.py` de 10 linhas + pacote `remember/` (auth, profiles, browse, player, library, social, admin e módulos de apoio) | Modularização pedida; testes mais simples |
| `templates/index.html` (quebrado), `_player.html`, `episode.html`, `auth_modals.html` | `home.html`, `browse.html`, `watch.html`, `auth/*.html` | Corrige o erro 500 e implementa o novo layout, o player e as páginas de conta |
| `static/css/netflix.css` (não usado) e `pages.css` | `static/css/remember.css` | Nova identidade visual e responsividade |
| `templates/admin/movies.html`, `movie_form.html`, `series_form.html`, `_fields.html`, `_errors.html` | `admin/contents.html`, `title_form.html` e demais telas do painel | Painel ampliado (vídeos, home, categorias, configurações, registros) |
| Tabelas `favorites`, `watch_history`, `ratings` (por usuário) | Continuam no banco (nada é apagado) + `my_list`, `history`, `profile_ratings` (por perfil) | Perfis independentes sem perder o legado |
