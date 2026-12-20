# Relatório de testes

Data da última rodada: 20/12/2026. Ambiente de teste: contêiner Linux, Python 3.13.18, Flask 3.1.3, Werkzeug 3.1.9, Jinja2 3.1.6, python-dotenv 1.2.x, gunicorn 23, Chromium 158 (Playwright) e ffmpeg 6.1.

## 1. Resumo

| Verificação | Resultado |
|---|---|
| Testes automatizados (57) | **57 de 57** aprovados em cerca de 15 s |
| Mesma suíte em Python 3.10, 3.11, 3.12 e 3.13 | **aprovada nas quatro versões** |
| Mesma suíte com as dependências mais antigas que o `requirements.txt` permite (Flask 3.1.0, Werkzeug 3.1.0, python-dotenv 1.0.0, gunicorn 22) | **aprovada** |
| Banco criado pelo **código original** aberto pelo Remember novo | **52 de 52** verificações aprovadas |
| Navegador real (Chromium): cadastro, perfis, home, detalhes, player, biblioteca e painel completo | aprovado depois das correções da seção 6 |
| Rolagem horizontal em 38 páginas a 390, 768 e 1024 px | **0 px** em todas |
| Barra superior de 1001 a 1920 px (visitante e usuário com nome de perfil longo) | sem estouro |
| Instalação limpa a partir do zip (ambiente virtual, `pip install`, testes, `python app.py`, `gunicorn app:app`) | aprovada (seção 7) |
| Zip extraído com `unzip` por um **usuário sem privilégios de administrador**: entrar na pasta e rodar os testes | aprovada (era a falha 16 da seção 6) |
| Site aberto com **todos os sites externos travados**, com o **armazenamento do navegador bloqueado** e com o **JavaScript desligado** (Chromium) | abre nas três situações, em 2,1 s, 2,1 s e 4,0 s; a versão anterior ficava em branco ou presa na tela de abertura (seção 3) |
| Suíte inteira com a codificação padrão do Python em ASCII (mais rígida que a do Windows sem UTF-8) | aprovada |

Para repetir os testes automatizados: `python -m unittest discover -s tests -v`. Eles usam um banco temporário por teste e não tocam no seu `cinequiz.db`.

## 2. Testes automatizados (57)

| Grupo | Testes | O que cobre |
|---|---|---|
| Migrations | 2 | Banco novo recebe 32 filmes, série de demonstração, seções e categorias. Banco no esquema antigo é migrado preservando usuários, filmes, favoritos, histórico e avaliações (viram dados do perfil), com backup automático e sem repetir trabalho ao reabrir |
| Public | 10 | Páginas públicas abrem; rascunho e janela de disponibilidade escondem conteúdo; filtros e ordenação; busca por ator, diretor, gênero e palavra-chave sem diferenciar acentos; filmes de demonstração com diretor, elenco e duração; tentativas de SQL injection inofensivas; XSS escapado; quiz sem gabarito exposto; links antigos `/?modal=login` redirecionam; **a página não depende de sites externos para abrir** (sem `@import` bloqueante, fontes em segundo plano, tela de abertura com rede de segurança) |
| Auth | 9 | Cadastro (hash, perfil padrão, verificação de e-mail), validações, e-mail duplicado, login e logout, **CSRF obrigatório em todo POST**, limite de tentativas, recuperação de senha, troca de senha, rotas privadas, usuário bloqueado perde o acesso |
| Profiles | 5 | Até 5 perfis, criar/editar/excluir, não excluir o último nem mexer em perfis de outra conta, dados independentes por perfil, exclusão em cascata, perfil infantil filtra o catálogo e bloqueia o chat |
| Library | 2 | Minha lista, curtir, avaliar, histórico; progresso, continuar assistindo (inclui o caso do episódio recém-aberto), remover e limpar histórico |
| Recommendations | 1 | Recomendações seguem o gosto de cada perfil e não repetem o que ele já conhece |
| Player | 5 | A série de demonstração só registra arquivos que existem; `/midia` com `Range` e HLS; aviso honesto quando não há vídeo; **só as qualidades cadastradas aparecem**; retomar progresso e contar visualização |
| AdminAccess | 5 | Painel exige login e recusa usuário comum; senha errada e bloqueio; papéis (só o administrador principal atribui); dashboard e gráficos (e o endereço antigo `/admin/estatisticas`); editor não acessa usuários nem configurações |
| AdminContent | 8 | CRUD de filme com upload, validação de arquivos, publicar, destacar e excluir; vídeos por arquivo, URL e HLS, duplicidade e legendas; série, temporada e episódio com ordem, publicação e cascata; seções, itens manuais e banners da home; usuários; configurações, manutenção e logotipo; registro de ações; backup (criar, listar, baixar e bloqueio de `../`) |
| SetupScript | 3 | `configurar_env.py` grava só o hash e uma chave aleatória, não sobrescreve um `.env` existente, recusa entradas inválidas; o `.env.example` não contém segredos |
| LocalMail | 1 | Fora do modo de teste, o código de recuperação aparece de fato no terminal (ver bug 11) |
| StartupHints | 1 | Sem `SECRET_KEY` e sem administrador, o servidor avisa no terminal o que fazer |
| Proxy | 1 | `TRUST_PROXY` só vale quando ligado |
| Helpers | 1 | Filtro de horário local marca UTC e escapa HTML |

## 3. Verificação em navegador real

Chromium 158 com o servidor rodando de verdade, banco temporário, janela de computador (1280 px) e de celular (390 px com toque). Cada linha foi executada por script e conferida também em captura de tela.

| Área | O que foi verificado |
|---|---|
| Conta e perfis | Cadastro pelo formulário, login, tela "Quem está assistindo?", criar perfil, trocar pelo menu, nome de perfil longo na barra superior |
| Home | Banner (próximo, anterior, pausar), botão "Minha lista" que acompanha cada slide, trailer abre e fecha com `Esc`, hover dos cartões, busca com sugestões ("nolan" lista os 3 filmes dele), menu do perfil, "Minha lista" continua após recarregar |
| Detalhes | Ficha com diretor, elenco e duração, curtir, avaliar, compartilhar (copia o link e avisa), semelhantes |
| Séries | Seletor de temporadas e lista de episódios com progresso |
| **Player (22 verificações)** | Metadados, play, visualização contada uma vez, "Pular introdução" aparece e salta, pause, barra de progresso, ±10 s, mudo, volume, velocidade 1,5×, menu de qualidade **só com 480p e 720p**, troca de qualidade mantém a posição, legendas (Português e English aparecem), lista de áudio, tela cheia, tecla `Espaço`, progresso salvo no banco, **retomar** após recarregar (6,3 s), contagem para o próximo episódio, avanço automático para o episódio 2, episódio marcado como concluído; episódio **HLS** reproduz |
| Biblioteca | "Continuar assistindo", histórico com data, remover item |
| **Painel, pela interface** | Login; gráficos desenhados; criar filme com pôster e banner enviados, destaque e publicação; enviar **dois MP4** (720p e 480p); qualidade duplicada recusada com mensagem; legenda **SRT** convertida para VTT e ativa no player; o filme novo vira o **primeiro slide** da home com "Assistir agora"; o MP4 enviado responde `206 Partial Content`; as 11 páginas do painel abrem |
| Responsivo | Varredura de rolagem horizontal em 38 páginas (21 de usuário, 6 de visitante, 11 do painel) a **390, 768 e 1024 px**; capturas de tablet (768 px) de home, catálogo, detalhe e player |

Os únicos "erros" no console do navegador foram os endereços bloqueados no ambiente de teste (YouTube, Google Fonts, VLibras): o site continua utilizável sem eles.

### Abertura em condições adversas

Teste feito depois do relato "não está abrindo". O navegador (Chromium) carrega a página inicial e o script mede em quanto tempo ela fica **utilizável** (barra superior visível e tela de abertura encerrada). "Sites externos travados" imita redes que descartam pacotes: a conexão fica pendurada, sem responder nem recusar (Google Fonts, VLibras, imagens externas).

| Situação | Versão anterior | Versão atual |
|---|---|---|
| Todos os sites externos travados | **Não abriu em 14 s**: página em branco, o documento nem terminava de carregar | Abre em **2,1 s** |
| `sessionStorage` bloqueado (visualizadores embutidos, cookies bloqueados) | **Presa na tela de abertura** para sempre, com erro de JavaScript | Abre em **2,1 s**, sem erros |
| JavaScript desligado | Presa na tela de abertura | Abre em **4,0 s** (a tela de abertura some sozinha por CSS) |

## 4. Migração de um banco criado pelo código original

Para provar a promessa de preservar os dados, usei o **código original** (do `Remember_com_login_1.zip`) para criar um banco: 2 usuários (um deles desativado), cadastro e favoritos pelas rotas originais, um filme e uma série cadastrados "pelo painel" com vídeo e legenda por URL (MP4 e HLS), um rascunho, histórico, avaliações, mensagem de chat e resultado de quiz. Esse arquivo foi aberto pelo Remember novo:

* Migrações 1, 2 e 3 registradas, backup `pre-migracao` criado e contendo o banco antigo intacto.
* Usuários idênticos (ID, nome, e-mail, **hash da senha**, ativo); a conta desativada continua desativada; **login com a senha antiga funciona**; senha errada continua recusada.
* Filme e série do administrador preservados (campos, destaque, rascunho continua rascunho); `video_url` e `subtitle_url` antigos viraram registros em `videos` e `subtitles` (com o formato HLS reconhecido); temporadas e episódios com os mesmos IDs; chat, salas e quiz preservados.
* Cada usuário ganhou um perfil com o primeiro nome; favoritos viraram "Minha lista" (IDs dos filmes de demonstração convertidos para os novos), histórico e avaliações foram para o perfil; as tabelas antigas continuam no banco.
* As páginas Minha lista e Histórico mostram os itens antigos; o player abre o filme com a URL externa e o episódio HLS; o administrador do `.env` entra no painel novo e vê tudo; reabrir o banco não duplica nada.

Resultado: **52 verificações, 52 aprovadas.**

## 5. Compatibilidade

| Combinação | Resultado |
|---|---|
| Python 3.10.20, 3.11.18, 3.12.3 e 3.13.18 (dependências atuais) | 57 de 57 em cada |
| Python 3.10 com Flask 3.1.0, Werkzeug 3.1.0, python-dotenv 1.0.0, gunicorn 22 | 57 de 57 |
| Python 3.10 com Flask 3.0.3 | **3 falhas** (upload de vídeo), por isso o `requirements.txt` exige `Flask>=3.1` |

## 6. Problemas encontrados pelos testes e corrigidos

| # | Problema | Como apareceu | Correção |
|---|---|---|---|
| 1 | Filtrar o catálogo por ano ou nota dava **erro 500** | Suíte | O template usava `int` e `float`, que não existem no Jinja |
| 2 | Criar categoria e excluir usuário travavam por 15 s (`database is locked`) | Suíte | O registro de ações abria uma segunda conexão dentro de uma transação aberta; a conexão passou a ser reaproveitada |
| 3 | Recomendações repetiam títulos já curtidos ou avaliados | Suíte | O que o perfil já conhece sai da lista |
| 4 | "Continuar assistindo" sumia quando o último episódio fora aberto por menos de 5 s | Navegador | A lógica volta ao episódio anterior em andamento |
| 5 | No banner principal, botões encostavam na prateleira, o título ficava espremido e, sem imagem, o fundo ficava vazio | Navegador | CSS do banner e degradê de reserva por título |
| 6 | Menu do celular transparente e sem busca | Navegador a 390 px | Fundo opaco e campo de busca no menu |
| 7 | Janela do trailer não fechava com `Esc` | Navegador | O foco vai para o botão de fechar (o player do YouTube capturava a tecla) |
| 8 | Horários do histórico e do painel apareciam em UTC | Navegador | Filtro `localtime` mostra no fuso do visitante |
| 9 | Episódio de demonstração dizia "24 min" para um vídeo de 24 s | Conferência | Texto corrigido |
| 10 | Login do painel colado à esquerda, texto dos gráficos minúsculo e tabelas largas estourando a tela do celular | Navegador | CSS do painel |
| 11 | **O código de recuperação de senha não aparecia no terminal** numa execução normal, embora a tela dissesse que apareceria | Revisão: o teste antigo forçava o nível de log e escondia o defeito | Logger em `INFO` fora dos testes, bloco `E-MAIL LOCAL` bem visível e teste que lê a saída real |
| 12 | Barra superior estourava **32 px a 1024 px** para visitantes (notebooks e tablet na horizontal) | Varredura em três larguras | Menu compacto até 1120 px e nome de perfil truncado |
| 13 | `Flask>=3.0` permitia uma versão em que o upload de vídeo falha | Teste com as versões mínimas | `Flask>=3.1` |
| 14 | O endereço `/admin/estatisticas` do original tinha sumido | Comparação de rotas | Voltou como alias; o endereço oficial segue `/admin/dashboard` |
| 15 | Sem `SECRET_KEY` ou sem administrador, o servidor iniciava calado | Instalação limpa | Avisos de partida com o comando a rodar (`configurar_env.py`) |
| 16 | **O zip entregue tinha a pasta principal sem permissão de entrada** (gravada como `rw-------`): ao extrair com `unzip` (Linux, Codespaces, terminal do Mac) dava `Permission denied` ao abrir a pasta | Relato "não está abrindo". Meus testes anteriores rodavam como administrador, que ignora permissões de arquivo; reproduzi extraindo como usuário sem privilégios | Pastas gravadas como `rwxr-xr-x` e conferência das permissões de cada entrada ao montar o zip |
| 17 | **Página em branco** quando o servidor do Google Fonts não respondia (rede que bloqueia ou descarta conexões): o `@import` no início do `style.css` travava a renderização | Navegador, com sites externos travados | Fontes em segundo plano (`<link media="print" onload>`): o texto aparece na hora com a fonte do sistema e troca quando a fonte chega |
| 18 | **Tela de abertura presa para sempre** se o navegador bloqueasse `sessionStorage` (visualizadores embutidos) ou o JavaScript falhasse | Navegador | Acesso ao armazenamento protegido por `try/catch` e, no CSS, a tela de abertura some sozinha em 3 s |

Problemas do projeto **original** (página inicial com erro 500, segredos no `.env.example` etc.) estão em [ANALISE_E_PLANO.md](ANALISE_E_PLANO.md).

## 7. Instalação limpa a partir do zip

Feita sobre o arquivo final, extraído em uma pasta vazia:

1. Ambiente virtual novo e `pip install -r requirements.txt` (resolveu Flask 3.1.3, Werkzeug 3.1.9, python-dotenv 1.2.x, gunicorn 23.0.0).
2. Os 57 testes rodam e passam.
3. `python configurar_env.py` (respostas por entrada padrão) cria o `.env` com permissão restrita, chave de 64 caracteres hexadecimais e o hash da senha, sem gravar a senha.
4. `python app.py`: 13 endereços públicos e do painel respondem 200; o vídeo de teste responde `206` com `Content-Range`; o login do administrador com a senha definida no passo 3 leva ao painel; o banco é criado com as migrações 1, 2 e 3, 32 filmes, 1 série, 3 vídeos e 2 legendas; nenhum erro no log.
5. `gunicorn app:app` atende as páginas principais.
6. Em um repositório Git novo, `.env`, `*.db`, envios e backups ficam ignorados, enquanto `media/demo/` (vídeos de teste) é versionado.
7. O zip não contém `.env`, bancos, caches, envios de teste nem nenhum valor do `.env` original (varredura do conteúdo de todos os arquivos).
8. O zip é extraído com `unzip` por um processo **sem o privilégio de ignorar permissões de arquivo** (como um usuário comum): todas as pastas vêm `rwxr-xr-x`, dá para entrar na pasta do projeto e os 57 testes passam.

## 8. O que não foi testado, ou tem limite

* **VS Code e GitHub Codespaces:** criei `.vscode/` e `.devcontainer/` (validados como JSON), mas **não abri o VS Code nem um Codespace**: o ambiente de teste é um contêiner sem essas ferramentas. Os comandos das instruções são os mesmos do terminal e foram executados.
* **Windows e macOS:** não testados diretamente. O código usa `pathlib`, codificação UTF-8 explícita (varri todos os `open()` e `read_text()` e rodei a suíte com a codificação padrão em ASCII), não depende de banco de fusos horários e não faz chamadas específicas de sistema; as instruções de PowerShell são as padrão do Python.
* **Navegadores:** só Chromium. Firefox e Safari não foram exercitados.
* **Simple Browser do VS Code e a janela de visualização do Codespaces:** não testados. O site não trava mais quando o armazenamento é bloqueado, mas o login depende de cookies, que esses visualizadores costumam bloquear; use o navegador normal.
* **1080p, 1440p e 4K:** o cadastro e o menu funcionam por arquivo registrado, mas só testei com 480p, 720p e HLS, porque o projeto de demonstração não traz arquivos maiores.
* **Sites externos:** no ambiente de teste YouTube, Google Fonts e VLibras estavam bloqueados; não vi pôsteres, trailers e Libras carregando. A interface tem plano B (degradê) e foi testada nessa condição.
* **E-mail de verdade (SMTP):** não testado; o modo local (terminal) sim.
* **Carga e desempenho:** não medidos. **Acessibilidade:** sem leitor de tela nem ferramenta automática (axe), como no projeto original; recomendo revisar antes de apresentar.
