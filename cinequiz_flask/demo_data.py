"""Dados de demonstração do Remember (filmes e perguntas do quiz).

Os filmes daqui são apenas um catálogo de exemplo com trailers públicos do YouTube.
"""

MOVIES = [
    {"id": 1, "title": "Django Livre", "year": 2012, "genre": "Aventura", "age": "16", "rating": "8.4", "trailer": "eUdM9vrCbow", "description": "Com a ajuda de um caçador de recompensas, Django parte em uma jornada para resgatar sua esposa.", "color": "#9b4b23"},
    {"id": 2, "title": "A Origem", "year": 2010, "genre": "Ficção científica", "age": "14", "rating": "8.8", "trailer": "R_VX0e0PX90", "description": "Um especialista em invadir sonhos recebe uma missão que pode mudar tudo.", "color": "#173e70"},
    {"id": 3, "title": "Interestelar", "year": 2014, "genre": "Ficção científica", "age": "10", "rating": "8.7", "trailer": "zSWdZVtXT7E", "description": "Uma equipe atravessa o espaço em busca de um futuro para a humanidade.", "color": "#263857"},
    {"id": 4, "title": "Avatar", "year": 2009, "genre": "Fantasia", "age": "12", "rating": "7.9", "trailer": "5PSNL1qE6VY", "description": "Em Pandora, um novo mundo transforma a vida de um ex-fuzileiro.", "color": "#16859b"},
    {"id": 5, "title": "O Grande Hotel Budapeste", "year": 2014, "genre": "Comédia", "age": "14", "rating": "8.1", "trailer": "1Fg5iWmQjwk", "description": "Um concierge e seu jovem aprendiz vivem uma aventura cheia de reviravoltas.", "color": "#a75b79"},
    {"id": 6, "title": "Divertida Mente", "year": 2015, "genre": "Animação", "age": "Livre", "rating": "8.1", "trailer": "1HFv47QHWJU", "description": "As emoções de Riley tentam se adaptar a uma grande mudança.", "color": "#e66e3d"},
    {"id": 7, "title": "O Cavaleiro das Trevas", "year": 2008, "genre": "Ação", "age": "12", "rating": "9.0", "trailer": "EXeTwQWrcwY", "description": "Batman enfrenta um adversário que desafia os limites de Gotham.", "color": "#28353c"},
    {"id": 8, "title": "De Volta para o Futuro", "year": 1985, "genre": "Aventura", "age": "Livre", "rating": "8.5", "trailer": "qvsgGtivCgs", "description": "Uma viagem inesperada no tempo coloca Marty em uma aventura inesquecível.", "color": "#397b91"},
    {"id": 9, "title": "Homem-Aranha: Através do Aranhaverso", "year": 2023, "genre": "Animação", "age": "10", "rating": "8.6", "trailer": "shW9i6k8cB0", "description": "Miles Morales atravessa dimensões e encontra diferentes versões do herói aracnídeo.", "color": "#9b233d"},
    {"id": 10, "title": "Gato de Botas: O Último Pedido", "year": 2022, "genre": "Animação", "age": "10", "rating": "7.8", "trailer": "tHb7WlgyaUc", "description": "O Gato de Botas parte em busca do último desejo para recuperar suas vidas.", "color": "#a96837"},
    {"id": 11, "title": "Super Mario Bros. O Filme", "year": 2023, "genre": "Animação", "age": "Livre", "rating": "7.0", "trailer": "TnGl01FkMMo", "description": "Mario e Luigi são levados a um reino fantástico cheio de desafios e personagens conhecidos.", "color": "#df4f36"},
    {"id": 12, "title": "Viva: A Vida é uma Festa", "year": 2017, "genre": "Animação", "age": "Livre", "rating": "8.4", "trailer": "Rvr68u6k5sI", "description": "Miguel viaja ao mundo dos mortos e descobre segredos sobre sua família e sua música.", "color": "#d68424"},
    {"id": 13, "title": "Encanto", "year": 2021, "genre": "Animação", "age": "Livre", "rating": "7.2", "trailer": "CaimKeDcudo", "description": "Mirabel tenta proteger sua família quando a magia da casa começa a desaparecer.", "color": "#448d61"},
    {"id": 14, "title": "Frozen: Uma Aventura Congelante", "year": 2013, "genre": "Animação", "age": "Livre", "rating": "7.4", "trailer": "TbQm5doF_Uc", "description": "Anna parte por uma paisagem congelada para encontrar sua irmã Elsa.", "color": "#458cb0"},
    {"id": 15, "title": "Moana: Um Mar de Aventuras", "year": 2016, "genre": "Aventura", "age": "Livre", "rating": "7.6", "trailer": "LKFuXETZUsI", "description": "Uma jovem navegadora cruza o oceano para ajudar seu povo e descobrir seu caminho.", "color": "#197d80"},
    {"id": 16, "title": "Harry Potter e a Pedra Filosofal", "year": 2001, "genre": "Fantasia", "age": "10", "rating": "7.6", "trailer": "VyHV0BRtdxo", "description": "Harry conhece Hogwarts e descobre um mundo de magia, amizade e mistérios.", "color": "#6a536f"},
    {"id": 17, "title": "Jogos Vorazes", "year": 2012, "genre": "Aventura", "age": "14", "rating": "7.2", "trailer": "mfmrPu43DF8", "description": "Katniss se voluntaria para participar de uma competição televisionada e perigosa.", "color": "#8e552c"},
    {"id": 18, "title": "Barbie", "year": 2023, "genre": "Comédia", "age": "12", "rating": "6.8", "trailer": "pBk4NYhWNMM", "description": "Uma viagem para o mundo real faz Barbie e Ken repensarem tudo o que conhecem.", "color": "#bd4e88"},
    {"id": 19, "title": "Duna: Parte Dois", "year": 2024, "genre": "Ficção científica", "age": "14", "rating": "8.5", "trailer": "Way9Dexny3w", "description": "Paul Atreides se une aos Fremen em uma jornada pelo deserto de Arrakis.", "color": "#c48643"},
    {"id": 20, "title": "Guardiões da Galáxia", "year": 2014, "genre": "Ficção científica", "age": "12", "rating": "8.0", "trailer": "2LIQ2-PZBC8", "description": "Um grupo improvável de aventureiros precisa proteger a galáxia.", "color": "#554c85"},
    {"id": 21, "title": "Pantera Negra", "year": 2018, "genre": "Ação", "age": "12", "rating": "7.3", "trailer": "xjDjIWPwcPU", "description": "T'Challa retorna a Wakanda para assumir seu lugar e proteger seu povo.", "color": "#4b3676"},
    {"id": 22, "title": "The Batman", "year": 2022, "genre": "Ação", "age": "14", "rating": "7.8", "trailer": "mqqft2x_Aa4", "description": "Batman investiga uma série de crimes que revela segredos de Gotham.", "color": "#24313d"},
    {"id": 23, "title": "Jurassic Park", "year": 1993, "genre": "Aventura", "age": "12", "rating": "8.2", "trailer": "QWBKEmWWL38", "description": "Uma visita a um parque de dinossauros se transforma em uma luta pela sobrevivência.", "color": "#55612c"},
    {"id": 24, "title": "Procurando Nemo", "year": 2003, "genre": "Animação", "age": "Livre", "rating": "8.2", "trailer": "wZdpNglLbt8", "description": "Marlin atravessa o oceano para encontrar seu filho Nemo.", "color": "#328da5"},
    {"id": 25, "title": "Ratatouille", "year": 2007, "genre": "Animação", "age": "Livre", "rating": "8.1", "trailer": "c3sBBRxDAqk", "description": "Remy sonha em cozinhar em Paris e encontra uma chance inesperada de mostrar seu talento.", "color": "#b84f45"},
    {"id": 26, "title": "WALL·E", "year": 2008, "genre": "Animação", "age": "Livre", "rating": "8.4", "trailer": "ZisWjdjs-gM", "description": "Um pequeno robô explorador encontra uma nova razão para cuidar da Terra.", "color": "#8c693d"},
    {"id": 27, "title": "Como Treinar o Seu Dragão", "year": 2010, "genre": "Fantasia", "age": "Livre", "rating": "8.1", "trailer": "2BP_F6HNzeQ", "description": "Soluço e Banguela mostram que amizade pode mudar a relação entre humanos e dragões.", "color": "#405c78"},
    {"id": 28, "title": "O Rei Leão", "year": 1994, "genre": "Animação", "age": "Livre", "rating": "8.5", "trailer": "4sj1MT05lAA", "description": "Simba cresce e aprende a enfrentar seu passado para voltar às Terras do Reino.", "color": "#c17834"},
    {"id": 29, "title": "A Viagem de Chihiro", "year": 2001, "genre": "Fantasia", "age": "Livre", "rating": "8.6", "trailer": "ByXuk9QqQkk", "description": "Chihiro entra em um mundo mágico e precisa encontrar coragem para salvar seus pais.", "color": "#638b79"},
    {"id": 30, "title": "Your Name", "year": 2016, "genre": "Animação", "age": "12", "rating": "8.4", "trailer": "a2GujJZfXpg", "description": "Dois adolescentes começam a trocar de corpo e tentam entender a conexão entre eles.", "color": "#826f9f"},
    {"id": 31, "title": "Homem-Aranha no Aranhaverso", "year": 2018, "genre": "Animação", "age": "10", "rating": "8.4", "trailer": "g4Hbz2jLxvQ", "description": "Miles Morales descobre que não é o único Homem-Aranha no multiverso.", "color": "#b52f49"},
    {"id": 32, "title": "O Castelo Animado", "year": 2004, "genre": "Fantasia", "age": "Livre", "rating": "8.2", "trailer": "iwROgK94zcM", "description": "Sophie encontra um castelo mágico e embarca em uma jornada de autoconhecimento.", "color": "#6d916f"},
]

QUIZ = [
    {"q": "Em qual filme um grupo entra nos sonhos de outras pessoas?", "options": ["Avatar", "A Origem", "Django Livre", "Interestelar"], "answer": 1},
    {"q": "Qual é o nome do planeta visitado em Avatar?", "options": ["Pandora", "Arrakis", "Krypton", "Naboo"], "answer": 0},
    {"q": "Qual filme acompanha uma viagem por um buraco de minhoca?", "options": ["Interestelar", "Divertida Mente", "O Grande Hotel Budapeste", "Django Livre"], "answer": 0},
    {"q": "Quem é o concierge central de O Grande Hotel Budapeste?", "options": ["Marty", "Gustave H.", "Cooper", "Django"], "answer": 1},
    {"q": "Qual filme apresenta as emoções Alegria e Tristeza?", "options": ["Avatar", "A Origem", "Divertida Mente", "Interestelar"], "answer": 2},
]
