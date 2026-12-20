# Funcionalidades implementadas

Lista completa, organizada na mesma ordem das 16 seções do roteiro. "Observação" marca onde a entrega tem um limite que você deve conhecer. Como cada item foi testado está em [RELATORIO_DE_TESTES.md](RELATORIO_DE_TESTES.md).

Números do projeto: **106 rotas**, **30 tabelas** (12 do original + 18 novas), **3 migrações**, **57 testes automatizados**.

## 1. Identidade visual

* Paleta própria: preto (principal), azul-marinho (secundária), azul elétrico (destaques), roxo em pequenos detalhes, texto branco e cinza-claro. Nenhum logotipo ou imagem da Netflix; a marca é o nome **Remember** com o símbolo ✦.
* Abertura animada do Remember (uma vez por sessão), entrada suave de cada página, efeito de hover nos cartões, banners cinematográficos, carrosséis horizontais com botões e rolagem por toque.
* Layout responsivo com pontos de quebra em 1000 px e 700 px; menu compacto no celular, com campo de busca próprio.
* Respeita "reduzir movimento" do sistema; painel de acessibilidade (tamanho do texto, alto contraste, destaque de links, reduzir animações), VLibras e links de atalho do projeto original foram mantidos.
* Observação: o `style.css` original continua sendo carregado e a nova folha `remember.css` vem por cima. As fontes (DM Sans e Manrope, do Google Fonts) carregam em segundo plano: sem internet, ou com o Google bloqueado, o site abre na hora com as fontes do sistema.

## 2. Cadastro e login

* Cadastro com nome, e-mail, senha e confirmação. Regra de senha: mínimo de 8 caracteres, com letras e números.
* Senhas guardadas com hash seguro (Werkzeug). Nunca em texto puro.
* **Validação de e-mail** por link com token; a página da conta mostra o estado e permite reenviar. Contas antigas já entram como verificadas.
* Login e logout (`GET` ou `POST` em `/sair`) e opção de manter conectado. O login e a recuperação de senha não revelam se um e-mail está cadastrado.
* **Recuperação de senha** por código de 6 dígitos, válido por 15 minutos, guardado com hash e apagado após o uso; limite de tentativas.
* **Alteração de senha** na página da conta (exige a senha atual).
* Sessão com cookie `HttpOnly` e `SameSite=Lax` (`Secure` com `COOKIE_SECURE=1`), sessão renovada no login (evita fixação de sessão), token CSRF renovado junto.
* Bloqueio temporário após 5 tentativas erradas (10 minutos).
* Usuário bloqueado pelo administrador perde a sessão na hora.
* Rotas privadas exigem login e perfil escolhido; rotas do painel exigem papel administrativo.
* Observação: sem SMTP configurado nenhum e-mail sai de verdade. O link de confirmação e o código de recuperação aparecem **no terminal** onde o servidor roda. Veja `SMTP_*` no `.env.example`.

## 3. Perfis individuais

* Até **5 perfis por conta**: criar, editar (nome, avatar, perfil infantil), excluir e selecionar. Não é possível excluir o último perfil.
* Tela **"Quem está assistindo?"** após o login e opção **Trocar de perfil** no menu.
* 8 avatares selecionáveis.
* **Perfil infantil:** só enxerga títulos com classificação Livre ou 10 (no catálogo, na busca, na home e nas recomendações) e não acessa o chat.
* **Dados independentes por perfil:** minha lista, curtidos, histórico, avaliações, progresso de reprodução e recomendações. Excluir um perfil apaga só os dados dele.
* Um perfil nunca consegue ler ou alterar perfis de outra conta (verificado por teste).

## 4. Página inicial

* Banner principal (hero) em rotação (destaques escolhidos no painel e banners cadastrados, até 8 slides) com título, sinopse e classificação, e os botões **Assistir agora**, **Assistir trailer** (quando só há trailer), **Mais informações** e **Adicionar à minha lista** (que muda para "Na minha lista" e acompanha cada slide).
* Carrosséis: **Continuar assistindo**, **Recomendados para você**, **Minha lista**, **Lançamentos**, **Novidades**, **Filmes populares**, **Séries populares**, **Mais assistidos** e uma prateleira por categoria.
* O administrador escolhe os destaques, cria/edita/oculta/reordena seções, monta seções manuais com títulos escolhidos a dedo e cria banners promocionais (veja a seção 11).
* Carrosséis que não têm itens para aquele perfil simplesmente não aparecem.

## 5. Catálogo

* Filmes, séries, animações e documentários, com categorias, gêneros e classificação indicativa (Livre, 10, 12, 14, 16, 18).
* Filtros por **tipo, gênero, ano, nota mínima** e ordenação por **relevância, popularidade, mais recentes, ano, nota e título**.
* **Busca inteligente** por título, ator, diretor, gênero e palavra-chave (descrição), sem diferenciar maiúsculas ou acentos, com sugestões enquanto digita.
* Páginas por categoria (`/categoria/<slug>`).
* Conteúdo em rascunho, despublicado ou fora da janela de disponibilidade nunca aparece para o público.

## 6. Página de detalhes

* Pôster, banner, título, sinopse, ano, duração, gêneros, elenco, diretor, classificação indicativa, nota, **trailer** (janela com o player do YouTube).
* Botões **Assistir**, **Curtir**, **Minha lista**, **Compartilhar** (usa o compartilhamento do aparelho; senão copia o link) e **avaliar** de 0 a 10.
* Seção **Semelhantes** (mesmo gênero, diretor ou elenco).
* Observação: os 32 filmes de demonstração têm ficha, trailer e pôster (miniatura pública do trailer no YouTube), mas **não têm arquivo de vídeo**: o projeto não distribui filmes comerciais. A página diz isso com honestidade e o botão Assistir só aparece quando há vídeo cadastrado.

## 7. Player de vídeo

* Play/pause, barra de progresso, tela cheia (botão, tecla `F` ou duplo clique), volume com memória, avançar/voltar 10 s, velocidade (0,5× a 2×), **legendas**, **seleção de áudio**, **retomar de onde parou** e **salvamento automático do progresso** (a cada 10 s e ao sair da página).
* Atalhos: `Espaço`/`K`, `←`/`J`, `→`/`L`, `↑` `↓` volume, `F`, `M`, `C` (legendas).
* Formatos: **MP4**, **WebM**, **HLS** (`.m3u8`, com hls.js incluído no projeto, ou nativo no Safari) e **URL externa autorizada** (qualquer endereço direto cadastrado pelo administrador).
* **Qualidades 480p, 720p, 1080p, 1440p e 4K correspondem aos arquivos realmente cadastrados.** O menu só lista o que existe; em HLS lista os níveis que o próprio manifesto traz, mais "Automática". Nada é simulado.
* Legendas `.vtt` (e `.srt`, convertido para `.vtt` no envio), várias por título.
* Áudio: cada fonte de vídeo tem idioma e tipo (original, dublado, comentário, audiodescrição); o player oferece a troca mantendo o ponto do vídeo. Observação: a troca é entre **fontes cadastradas**, não entre faixas dentro de um mesmo arquivo MP4.
* Contagem de visualização uma vez por reprodução, "pular introdução" quando o episódio tem marcação, contagem regressiva para o próximo episódio, aviso claro quando o vídeo não carrega.
* Arquivos enviados são servidos por `/midia/...` com suporte a `Range` (avançar sem baixar tudo).

## 8. Séries

* Série, temporadas e episódios, cada episódio com título, sinopse, duração, miniatura, ordem, vídeo e legendas.
* Seletor de temporadas, lista de episódios com progresso, **próximo** e **anterior** no player, **reprodução automática** do próximo, **pular introdução** (início e fim configurados por episódio em segundos).
* Publicar/despublicar temporadas e episódios; reordenar episódios; apagar uma série apaga temporadas, episódios e mídia dela.
* A série **A Estação (demonstração)** vem com vídeos de teste reais de 24 s (480p e 720p em MP4, um episódio em HLS e legendas em português e inglês) para você ver tudo funcionando sem cadastrar nada.

## 9. Minha lista, curtidos e histórico (por perfil)

* **Minha lista** (adicionar e remover filmes e séries, filtrar por tipo), **Curtidos** e **Histórico** (data e hora da última reprodução no fuso do visitante, remover um título, limpar tudo).
* **Continuar assistindo** inteligente: filmes pelo ponto em que pararam; séries pelo episódio em andamento ou o seguinte quando o anterior terminou; some quando a série acaba.

## 10. Recomendações

* Calculadas por perfil a partir de **gêneros assistidos, curtidos, avaliações, histórico, minha lista, diretor e elenco**, com o motivo exibido ("Porque você gostou de ...").
* Não repetem o que o perfil já assistiu, curtiu, avaliou ou guardou; respeitam a classificação do perfil infantil.
* Perfis sem histórico recebem os títulos mais bem avaliados e populares ("Em alta no Remember"). Dois perfis da mesma conta recebem recomendações diferentes (verificado por teste).
* Observação: é um cálculo local por afinidade, sem modelo de IA nem serviço externo.

## 11. Painel administrativo

Endereço: `/admin/login` (separado do login do público).

* **Acesso e permissões:** administrador principal (definido no `.env`), **Administradores** e **Editores** (definidos no banco). O administrador principal é o único que muda papéis, configurações e backups; administradores gerenciam conteúdo, usuários e registros; editores só cuidam do conteúdo. Cada requisição revalida o papel.
* **Dashboard:** totais de usuários, perfis, filmes, séries, episódios e visualizações; usuários ativos (com visualização nos últimos 30 dias); filmes mais assistidos e mais curtidos; cadastros recentes; **4 gráficos** (crescimento de usuários e visualizações dos últimos 30 dias, conteúdos populares, categorias mais assistidas).
* **Filmes e séries:** criar, editar, excluir, **publicar/despublicar, salvar como rascunho, destacar**; pôster, banner e trailer; sinopse, elenco, diretor, gênero, classificação, ano, duração, nota e janela de disponibilidade (de/até).
* **Vídeos de cada título:** envio de arquivo (MP4/WebM) ou **URL autorizada**, qualidade, formato (MP4/HLS/WebM), codec, idioma e tipo de áudio; vários por título; qualidade duplicada é recusada; **legendas** `.vtt`/`.srt`.
* **Séries:** temporadas, episódios (sinopse, duração, miniatura, vídeo, introdução), reordenar, publicar e despublicar.
* **Usuários:** listar, pesquisar, ver dados cadastrais, perfis, histórico e curtidos, bloquear e desbloquear, excluir conta, atribuir papéis.
* **Página inicial:** seções (criar, editar, ocultar, reordenar, limite de itens, itens manuais), banners promocionais e destaques.
* **Categorias:** criar, editar, excluir, reordenar, ocultar e associar filmes e séries.
* **Configurações:** nome e slogan da plataforma, **logotipo** (envio de imagem), aviso para os usuários, **cadastro aberto/fechado**, **modo de manutenção** com mensagem (o público vê a página de manutenção, o painel continua acessível).
* **Registros de ações administrativas** (quem, o quê, alvo, IP, data) e **backup do SQLite** (criar, listar e baixar cópias; a cópia é consistente mesmo com o site no ar).

## 12. Segurança

* Hash de senhas; **CSRF** em todo POST (formulário ou cabeçalho `X-CSRF-Token`); consultas SQL **sempre parametrizadas** (tentativas de injeção testadas); escape automático de HTML (XSS testado).
* **Uploads validados pelo conteúdo** (bytes iniciais, não só a extensão), com nome aleatório e limite de tamanho: imagens até 4 MB; vídeos até `MAX_VIDEO_MB` (padrão 1024), só para administradores autenticados.
* Cabeçalhos de segurança (`nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS sob HTTPS), `Cache-Control: no-store` nas áreas privadas, proteção contra *path traversal* nas rotas de arquivos.
* Limite de tentativas de login e de recuperação de senha; modo de manutenção (503); segredo obrigatório em produção (`FLASK_ENV=production`).
* Logs de ações administrativas e backups (automático antes de migrar, manual no painel).
* Observação: o limite de tentativas fica **na memória do processo**; com vários processos (gunicorn com vários workers) cada um conta separado. Para produção séria, troque por Redis.

## 13. Banco de dados

SQLite com chaves estrangeiras, modo WAL e índices nas consultas frequentes. Tabelas:

| Área | Tabelas |
|---|---|
| Contas e perfis | `users`, `profiles`, `reset_codes` |
| Conteúdo | `movies`, `series`, `seasons`, `episodes`, `categories`, `content_categories` |
| Mídia | `videos` (arquivo/URL, qualidade, formato, codec, **idioma e tipo de áudio**), `subtitles` |
| Interação por perfil | `my_list`, `likes`, `history`, `playback_progress`, `profile_ratings`, `recommendations` |
| Análise | `views` |
| Página inicial | `home_sections`, `home_section_items`, `banners` |
| Plataforma | `settings`, `admin_logs`, `schema_migrations` |
| Mantidas do original | `favorites`, `watch_history`, `ratings`, `quiz_results`, `chat_messages`, `rooms` |

* **Migrações versionadas** (`schema_migrations`): 1 = esquema original, 2 = streaming, 3 = dados. São idempotentes e rodam sozinhas ao iniciar. Antes de alterar um banco que já tem dados, o sistema faz **backup automático** em `backups/` (guarda os 20 mais recentes).
* Decisões de modelagem: "Áudios" são as colunas de idioma e tipo de cada fonte em `videos` (não há tabela à parte); "Gêneros" são o campo de gênero de cada título, sincronizado com `categories`. IDs públicos: filme = id + 10000, série = id + 20000.

## 14. Estrutura do código

```
app.py                    entrada (python app.py / flask run / gunicorn app:app)
remember/                 pacote da aplicação
  __init__.py             fábrica create_app, migrações na partida, proteção global
  config.py  db.py  util.py  settings.py  security.py  migrations.py
  catalog.py              consultas do catálogo, recomendações, continuar assistindo
  auth.py  profiles.py  browse.py  player.py  library.py  social.py
  admin/                  login, conteúdo, curadoria, usuários, sistema
templates/  static/{css,js,uploads}  media/  backups/  tests/  docs/  tools/
```

## 15. Requisitos importantes

* Tudo ligado ao Flask e ao SQLite: nenhum botão ou formulário é decorativo (varridos nos testes de navegador).
* Funciona no celular (testado a 390 px) e no computador.
* Preserva dados e funcionalidades do original (provado com banco criado pelo código antigo).
* Sem conteúdo protegido: os filmes de demonstração só têm metadados e trailers públicos; os vídeos de teste da série foram gerados no projeto com ffmpeg (`tools/make_demo_media.sh`).

## 16. Entrega

`requirements.txt` (Flask, python-dotenv e gunicorn, os mesmos do original), instruções de instalação, de VS Code e de GitHub Codespaces no [README](../README.md), esta lista de funcionalidades, o [relatório de testes](RELATORIO_DE_TESTES.md) e a [análise do projeto original](ANALISE_E_PLANO.md).

## Extras que não foram pedidos

* `configurar_env.py`: cria o `.env` com chave secreta aleatória e hash da senha, em uma pergunta.
* `.devcontainer/` (GitHub Codespaces) e `.vscode/launch.json` (depurar no VS Code).
* Suporte opcional a proxy reverso (`TRUST_PROXY=1`).
* Fuso horário do visitante nos horários exibidos (o banco guarda tudo em UTC).
* Abertura à prova de falhas: o site abre mesmo com sites externos bloqueados ou fora do ar, e a tela de abertura nunca fica presa (some sozinha em 3 s se o JavaScript ou o armazenamento do navegador falharem).
