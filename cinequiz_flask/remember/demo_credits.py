"""Ficha técnica (direção, elenco principal e duração) dos 32 títulos de demonstração.

São informações públicas e factuais, usadas só para que a busca por ator/diretor e a página de detalhes
tenham o que mostrar logo na primeira execução. Chave = id original do título em ``demo_data.MOVIES``.
Para animações, o elenco são as vozes do original. Tudo pode ser editado no painel administrativo.
"""

# id: (direção, elenco, duração em minutos)
CREDITS = {
    1: ("Quentin Tarantino", "Jamie Foxx, Christoph Waltz, Leonardo DiCaprio, Samuel L. Jackson", 165),
    2: ("Christopher Nolan", "Leonardo DiCaprio, Joseph Gordon-Levitt, Elliot Page, Tom Hardy", 148),
    3: ("Christopher Nolan", "Matthew McConaughey, Anne Hathaway, Jessica Chastain, Michael Caine", 169),
    4: ("James Cameron", "Sam Worthington, Zoe Saldaña, Sigourney Weaver, Stephen Lang", 162),
    5: ("Wes Anderson", "Ralph Fiennes, Tony Revolori, F. Murray Abraham, Saoirse Ronan", 99),
    6: ("Pete Docter", "Amy Poehler, Phyllis Smith, Bill Hader, Lewis Black", 95),
    7: ("Christopher Nolan", "Christian Bale, Heath Ledger, Aaron Eckhart, Michael Caine, Gary Oldman", 152),
    8: ("Robert Zemeckis", "Michael J. Fox, Christopher Lloyd, Lea Thompson, Crispin Glover", 116),
    9: ("Joaquim Dos Santos, Kemp Powers, Justin K. Thompson", "Shameik Moore, Hailee Steinfeld, Oscar Isaac, Jake Johnson", 140),
    10: ("Joel Crawford", "Antonio Banderas, Salma Hayek, Harvey Guillén, Florence Pugh", 102),
    11: ("Aaron Horvath, Michael Jelenic", "Chris Pratt, Anya Taylor-Joy, Charlie Day, Jack Black", 92),
    12: ("Lee Unkrich", "Anthony Gonzalez, Gael García Bernal, Benjamin Bratt, Alanna Ubach", 105),
    13: ("Jared Bush, Byron Howard", "Stephanie Beatriz, María Cecilia Botero, John Leguizamo, Diane Guerrero", 102),
    14: ("Chris Buck, Jennifer Lee", "Kristen Bell, Idina Menzel, Jonathan Groff, Josh Gad", 102),
    15: ("Ron Clements, John Musker", "Auliʻi Cravalho, Dwayne Johnson, Rachel House, Temuera Morrison", 107),
    16: ("Chris Columbus", "Daniel Radcliffe, Rupert Grint, Emma Watson, Alan Rickman", 152),
    17: ("Gary Ross", "Jennifer Lawrence, Josh Hutcherson, Liam Hemsworth, Woody Harrelson", 142),
    18: ("Greta Gerwig", "Margot Robbie, Ryan Gosling, America Ferrera, Kate McKinnon", 114),
    19: ("Denis Villeneuve", "Timothée Chalamet, Zendaya, Rebecca Ferguson, Javier Bardem", 166),
    20: ("James Gunn", "Chris Pratt, Zoe Saldaña, Dave Bautista, Bradley Cooper", 121),
    21: ("Ryan Coogler", "Chadwick Boseman, Michael B. Jordan, Lupita Nyong'o, Danai Gurira", 134),
    22: ("Matt Reeves", "Robert Pattinson, Zoë Kravitz, Paul Dano, Colin Farrell", 176),
    23: ("Steven Spielberg", "Sam Neill, Laura Dern, Jeff Goldblum, Richard Attenborough", 127),
    24: ("Andrew Stanton", "Albert Brooks, Ellen DeGeneres, Alexander Gould, Willem Dafoe", 100),
    25: ("Brad Bird", "Patton Oswalt, Ian Holm, Lou Romano, Brian Dennehy", 111),
    26: ("Andrew Stanton", "Ben Burtt, Elissa Knight, Jeff Garlin, Fred Willard", 98),
    27: ("Chris Sanders, Dean DeBlois", "Jay Baruchel, Gerard Butler, America Ferrera, Craig Ferguson", 98),
    28: ("Roger Allers, Rob Minkoff", "Matthew Broderick, Jeremy Irons, James Earl Jones, Jonathan Taylor Thomas", 88),
    29: ("Hayao Miyazaki", "Rumi Hiiragi, Miyu Irino, Mari Natsuki, Takashi Naito", 125),
    30: ("Makoto Shinkai", "Ryunosuke Kamiki, Mone Kamishiraishi, Ryo Narita, Aoi Yuki", 106),
    31: ("Bob Persichetti, Peter Ramsey, Rodney Rothman", "Shameik Moore, Jake Johnson, Hailee Steinfeld, Mahershala Ali", 117),
    32: ("Hayao Miyazaki", "Chieko Baisho, Takuya Kimura, Akihiro Miwa, Tatsuya Gashuin", 119),
}


def credits_for(legacy_id: int):
    """(direção, elenco, duração em texto) ou strings vazias se o título não tiver ficha."""
    row = CREDITS.get(legacy_id)
    if not row:
        return "", "", ""
    director, cast, minutes = row
    return director, cast, f"{minutes // 60}h {minutes % 60:02d}min" if minutes >= 60 else f"{minutes}min"
