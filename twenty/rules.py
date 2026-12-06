import re
import secrets

from twenty.setting import clean_text

MAX_QUESTIONS = 20
HINT_AFTER = 10
MAX_LINE = 200

SECRETS = [
    {
        "id": "elephant",
        "name": "elephant",
        "aliases": ["elephants"],
        "category": "animal",
        "facts": [
            "It is an animal",
            "It is very big",
            "It has trunk",
            "It has four legs",
            "It is grey",
            "It lives on land",
            "It eats plants",
            "It lives in Africa or Asia",
            "It has big ears",
        ],
    },
    {
        "id": "donald_trump",
        "name": "Donald Trump",
        "aliases": ["trump", "donald j trump"],
        "category": "public figure",
        "facts": [
            "He is a real person",
            "He is an American businessman and politician",
            "He served as the 45th and 47th President of the United States",
            "He was the host of the reality TV show The Apprentice",
            "He is known for his red ties and blonde hairstyle",
            "He uses the slogan Make America Great Again",
            "He owns golf courses and hotels",
        ],
    },
    {
        "id": "doge",
        "name": "Doge",
        "aliases": ["kabosu", "shiba inu meme", "cheems"],
        "category": "meme",
        "facts": [
            "It is a famous internet meme",
            "It features a Japanese Shiba Inu dog",
            "The dog in the original photo is named Kabosu",
            "It is usually paired with colorful Comic Sans text",
            "Common phrases include 'such wow' and 'much amaze'",
            "It inspired a cryptocurrency called Dogecoin",
        ],
    },
    {
        "id": "rick_astley",
        "name": "Rick Astley",
        "aliases": ["rickroll", "rick roll", "never gonna give you up"],
        "category": "meme",
        "facts": [
            "He is an English singer and internet meme icon",
            "His 1987 hit song is 'Never Gonna Give You Up'",
            "Tricking someone into clicking his music video is called a rickroll",
            "He wears a trench coat and dances in the famous video",
            "He has red hair and a deep singing voice",
        ],
    },
    {
        "id": "elon_musk",
        "name": "Elon Musk",
        "aliases": ["musk"],
        "category": "public figure",
        "facts": [
            "He is a real person",
            "He is a billionaire tech entrepreneur",
            "He is the CEO of Tesla and SpaceX",
            "He bought Twitter and renamed it to X",
            "He frequently posts memes online",
            "He was born in South Africa",
        ],
    },
    {
        "id": "grumpy_cat",
        "name": "Grumpy Cat",
        "aliases": ["tardar sauce"],
        "category": "meme",
        "facts": [
            "It is an animal and an internet meme",
            "It is a cat with a permanently angry facial expression",
            "Its real name was Tardar Sauce",
            "Its frown was caused by feline dwarfism and an underbite",
            "It became famous on Reddit in 2012",
        ],
    },
    {
        "id": "pepe_the_frog",
        "name": "Pepe the Frog",
        "aliases": ["pepe", "sad frog", "feels bad man"],
        "category": "meme",
        "facts": [
            "It is a fictional cartoon character and internet meme",
            "It is a green anthropomorphic frog",
            "It was created by cartoonist Matt Furie in 2005",
            "One of its earliest catchphrases is 'Feels bad man'",
            "It has hundreds of reaction variants like Sad Pepe and Smug Pepe",
        ],
    },
    {
        "id": "gigachad",
        "name": "GigaChad",
        "aliases": ["giga chad", "ernest khalimov"],
        "category": "meme",
        "facts": [
            "It is a popular internet meme",
            "It features a black-and-white photo of an extremely muscular man",
            "He has a sharply defined jawline and beard",
            "It is used to represent someone with ultimate confidence or a bold opinion",
            "It is often paired with the song 'Can You Feel My Heart'",
        ],
    },
    {
        "id": "pikachu",
        "name": "Pikachu",
        "aliases": ["surprised pikachu"],
        "category": "fictional character",
        "facts": [
            "It is a fictional creature from Pokemon",
            "It is yellow with black-tipped ears and red cheeks",
            "It is an Electric-type mouse Pokemon",
            "It is the main partner of Ash Ketchum",
            "A low-resolution frame of its shocked face is a famous reaction meme",
        ],
    },
]

SECRETS.extend([
    {
        "id": 'tiger',
        "name": 'Tiger',
        "aliases": ['tigers'],
        "category": 'animal',
        "facts": [
            'It has a coat with dark stripes',
            'It is a large wild cat',
            'It eats meat',
            'It lives in parts of Asia',
            'It has four legs',
            'It can swim',
            'It hunts other animals',
        ],
    },
    {
        "id": 'penguin',
        "name": 'Penguin',
        "aliases": ['penguins'],
        "category": 'animal',
        "facts": [
            'It is a bird that cannot fly',
            'It has feathers',
            'It can swim underwater',
            'It eats fish and other marine animals',
            'It walks on two legs',
            'Many species live in the Southern Hemisphere',
            'It lays eggs',
        ],
    },
    {
        "id": 'capybara',
        "name": 'Capybara',
        "aliases": ['capybaras'],
        "category": 'animal',
        "facts": [
            'It is the largest living rodent',
            'It lives in South America',
            'It eats plants',
            'It is an excellent swimmer',
            'It has four legs',
            'It often lives in groups',
            'It has brown fur',
        ],
    },
    {
        "id": 'octopus',
        "name": 'Octopus',
        "aliases": ['octopuses', 'octopi'],
        "category": 'animal',
        "facts": [
            'It has eight arms',
            'It lives in the ocean',
            'It has a soft body',
            'It can release ink to escape danger',
            'It can change its appearance for camouflage',
            'It eats other animals',
            'It has three hearts',
        ],
    },
    {
        "id": 'albert_einstein',
        "name": 'Albert Einstein',
        "aliases": ['einstein'],
        "category": 'public figure',
        "facts": [
            'He was a theoretical physicist',
            'He was born in Germany',
            'He developed the theory of relativity',
            'He received a Nobel Prize in Physics',
            'He is associated with the equation E equals m c squared',
            'He had distinctive unruly hair',
            'He was born in 1879',
        ],
    },
    {
        "id": 'michael_jackson',
        "name": 'Michael Jackson',
        "aliases": ['king of pop'],
        "category": 'public figure',
        "facts": [
            'He was an American singer and dancer',
            'He was known for performing the moonwalk',
            'He released the album Thriller',
            'He performed with his brothers in the Jackson 5',
            'He often wore a single sparkling glove',
            'He was born in 1958',
            'He was famous for pop music',
        ],
    },
    {
        "id": 'p_ramlee',
        "name": 'P. Ramlee',
        "aliases": ['p ramlee', 'teuku zakaria', 'teuku zakaria bin teuku nyak puteh'],
        "category": 'public figure',
        "facts": [
            'He was a celebrated Malay actor and musician',
            'He was born in Penang',
            'He directed and acted in films',
            'He starred in the Bujang Lapok films',
            'He composed and performed songs',
            'He was born in 1929',
            'He was associated with the golden age of Malay cinema',
        ],
    },
    {
        "id": 'naruto',
        "name": 'Naruto Uzumaki',
        "aliases": ['naruto', 'uzumaki naruto'],
        "category": 'fictional character',
        "facts": [
            'He is a ninja from a Japanese manga and anime series',
            'He usually wears orange clothing',
            'He has blond hair and marks on his cheeks',
            'He dreams of becoming Hokage',
            'He can create shadow clones',
            'He has a powerful nine-tailed fox sealed inside him',
            'He enjoys eating ramen',
        ],
    },
    {
        "id": 'batman',
        "name": 'Batman',
        "aliases": ['bruce wayne', 'the dark knight', 'the caped crusader'],
        "category": 'fictional character',
        "facts": [
            'He is a superhero who wears a dark cape and cowl',
            'He protects Gotham City',
            'He is a wealthy businessman in his civilian identity',
            'He has no innate superhuman powers',
            'He uses gadgets and detective skills',
            'He is associated with a bat-shaped symbol',
            'The Joker is one of his enemies',
        ],
    },
    {
        "id": 'spider_man',
        "name": 'Spider-Man',
        "aliases": ['spiderman', 'spider man', 'peter parker'],
        "category": 'fictional character',
        "facts": [
            'He is a superhero who can climb walls',
            'He gained powers after being bitten by a spider',
            'He uses web shooters in many versions',
            'He often wears a red and blue costume',
            'He has a danger-sensing ability',
            'He is a Marvel Comics character',
            'He is associated with the city of New York',
        ],
    },
    {
        "id": 'spongebob',
        "name": 'SpongeBob SquarePants',
        "aliases": ['spongebob', 'sponge bob', 'sponge bob square pants'],
        "category": 'fictional character',
        "facts": [
            'He is a yellow cartoon sea sponge',
            'He lives in a pineapple under the sea',
            'He works as a fry cook',
            'His best friend is a pink starfish',
            'He lives in Bikini Bottom',
            'He wears square brown shorts',
            'He is known for his cheerful personality',
        ],
    },
    {
        "id": 'nasi_lemak',
        "name": 'Nasi Lemak',
        "aliases": ['nasi lemak malaysia'],
        "category": 'food',
        "facts": [
            'It is a rice dish cooked with coconut milk',
            'It is popular in Malaysia',
            'It is often served with sambal',
            'It commonly includes anchovies and peanuts',
            'It is often served with cucumber and egg',
            'It can be eaten for breakfast',
            'It is sometimes wrapped in a banana leaf',
        ],
    },
    {
        "id": 'roti_canai',
        "name": 'Roti Canai',
        "aliases": ['roti canai malaysia'],
        "category": 'food',
        "facts": [
            'It is a flaky flatbread',
            'It is popular in Malaysia',
            'It is made from dough',
            'It is commonly cooked on a flat griddle',
            'It is often served with dhal or curry',
            'It can be crispy outside and soft inside',
            'It is commonly sold at mamak restaurants',
        ],
    },
    {
        "id": 'durian',
        "name": 'Durian',
        "aliases": ['durians', 'king of fruits'],
        "category": 'food',
        "facts": [
            'It has a large spiky shell',
            'It is a fruit',
            'It has a strong smell',
            'It grows in Southeast Asia',
            'It has soft creamy flesh',
            'Its edible flesh surrounds large seeds',
            'It comes in different varieties',
        ],
    },
    {
        "id": 'pizza',
        "name": 'Pizza',
        "aliases": ['pizzas'],
        "category": 'food',
        "facts": [
            'It is often a round baked dish with toppings',
            'It usually has a dough base',
            'It often includes tomato sauce and cheese',
            'It is strongly associated with Italy',
            'It is commonly sliced before serving',
            'It can have meat or vegetable toppings',
            'It is usually cooked in an oven',
        ],
    },
    {
        "id": 'sushi',
        "name": 'Sushi',
        "aliases": ['sushis'],
        "category": 'food',
        "facts": [
            'It is a Japanese dish made with vinegared rice',
            'It may contain fish',
            'It can include vegetables',
            'Some varieties are wrapped in seaweed',
            'It is often served in bite-sized portions',
            'It can be served with soy sauce',
            'Not all varieties contain raw fish',
        ],
    },
    {
        "id": 'umbrella',
        "name": 'Umbrella',
        "aliases": ['umbrellas'],
        "category": 'object',
        "facts": [
            'It opens into a canopy above a person',
            'It is used for protection from rain',
            'Some versions provide shade from sunlight',
            'It usually has a handle',
            'It often has a folding frame',
            'It can be carried by hand',
            'It is commonly made with fabric and metal or plastic',
        ],
    },
    {
        "id": 'telescope',
        "name": 'Telescope',
        "aliases": ['telescopes'],
        "category": 'object',
        "facts": [
            'It helps people observe distant objects',
            'It is commonly used in astronomy',
            'It can collect and focus light',
            'It may use lenses or mirrors',
            'It can be used to observe the moon',
            'It may be mounted on a tripod',
            'Some versions operate in space',
        ],
    },
    {
        "id": 'guitar',
        "name": 'Guitar',
        "aliases": ['guitars'],
        "category": 'object',
        "facts": [
            'It is a stringed musical instrument',
            'It commonly has six strings',
            'It has a neck and a body',
            'It can be played by strumming or plucking',
            'It may be acoustic or electric',
            'It is used in many styles of music',
            'It often has frets',
        ],
    },
    {
        "id": 'bicycle',
        "name": 'Bicycle',
        "aliases": ['bicycles', 'bike', 'bikes', 'cycle'],
        "category": 'object',
        "facts": [
            'It is a vehicle commonly powered by pedalling',
            'It usually has two wheels',
            'It has handlebars',
            'It has a seat',
            'It is used for transportation and exercise',
            'It commonly has brakes',
            'Many versions use a chain to transmit power',
        ],
    },
    {
        "id": 'smartphone',
        "name": 'Smartphone',
        "aliases": ['smartphones', 'mobile phone', 'cell phone', 'smart phone'],
        "category": 'object',
        "facts": [
            'It is a portable electronic device with a touchscreen',
            'It can make phone calls',
            'It can connect to the internet',
            'It usually has a camera',
            'It can run applications',
            'It uses a rechargeable battery',
            'It can send text messages',
        ],
    },
    {
        "id": 'petronas_twin_towers',
        "name": 'Petronas Twin Towers',
        "aliases": ['petronas towers', 'klcc twin towers', 'twin towers kuala lumpur'],
        "category": 'place',
        "facts": [
            'It consists of two matching skyscrapers connected by a skybridge',
            'It is located in Kuala Lumpur',
            'It is a famous landmark in Malaysia',
            'It has a stainless steel and glass exterior',
            'Its towers were once the tallest buildings in the world',
            'It is used partly as office space',
            'It stands near a large public park',
        ],
    },
    {
        "id": 'eiffel_tower',
        "name": 'Eiffel Tower',
        "aliases": ['tour eiffel'],
        "category": 'place',
        "facts": [
            'It is a tall iron lattice structure',
            'It is located in Paris',
            'It is a famous French landmark',
            'It was completed in 1889',
            'It was built for a world exhibition',
            'It has observation levels',
            'It stands near the River Seine',
        ],
    },
    {
        "id": 'great_pyramid_of_giza',
        "name": 'Great Pyramid of Giza',
        "aliases": ['pyramid of khufu', 'great pyramid', 'khufu pyramid'],
        "category": 'place',
        "facts": [
            'It is an ancient stone monument in Egypt',
            'It has a square base and sloping triangular sides',
            'It was built for a pharaoh',
            'It is located on the Giza plateau',
            'It is one of the Seven Wonders of the Ancient World',
            'It contains internal chambers',
            'It was built thousands of years ago',
        ],
    },
    {
        "id": 'mount_everest',
        "name": 'Mount Everest',
        "aliases": ['everest', 'sagarmatha', 'chomolungma'],
        "category": 'place',
        "facts": [
            'It is the highest mountain above sea level',
            'It is in the Himalayas',
            'It lies on the border of Nepal and China',
            'It is covered with snow and ice at high elevations',
            'Climbing it requires dealing with extreme altitude',
            'It rises more than eight thousand metres above sea level',
            'It attracts mountaineers from around the world',
        ],
    },
    {
        "id": 'taj_mahal',
        "name": 'Taj Mahal',
        "aliases": ['the taj'],
        "category": 'place',
        "facts": [
            'It is a white marble mausoleum',
            'It is located in Agra, India',
            'It was commissioned by a Mughal emperor',
            'It has a large central dome',
            'It was built in memory of a woman',
            'It is a UNESCO World Heritage Site',
            'It is surrounded by formal gardens',
        ],
    },
    {
        "id": 'minecraft',
        "name": 'Minecraft',
        "aliases": ['mine craft'],
        "category": 'gaming',
        "facts": [
            'It is a sandbox video game with a block-based world',
            'Players can mine resources',
            'Players can craft items and build structures',
            'It has survival and creative modes',
            'It features hostile creatures that can explode',
            'It has a distinctive pixelated visual style',
            'Players can explore underground caves',
        ],
    },
    {
        "id": 'tetris',
        "name": 'Tetris',
        "aliases": ['tetris game'],
        "category": 'gaming',
        "facts": [
            'It is a puzzle video game about arranging falling blocks',
            'The pieces consist of four squares',
            'Players rotate and move the pieces',
            'Completing a horizontal line clears it',
            'It was created in the Soviet Union',
            'The game typically becomes harder as play progresses',
            'It is played on many different devices',
        ],
    },
    {
        "id": 'pac_man',
        "name": 'Pac-Man',
        "aliases": ['pacman', 'pac man'],
        "category": 'gaming',
        "facts": [
            'It is an arcade game featuring a yellow round character',
            'Players navigate a maze',
            'The player collects dots',
            'Ghosts pursue the player',
            'Power pellets temporarily change the balance of play',
            'It was released in 1980',
            'It originated in Japan',
        ],
    },
    {
        "id": 'super_mario_bros',
        "name": 'Super Mario Bros.',
        "aliases": ['super mario brothers', 'super mario bros', 'super mario brothers game'],
        "category": 'gaming',
        "facts": [
            'It is a classic side-scrolling platform video game',
            'It features a plumber as its main hero',
            'Players jump over obstacles and enemies',
            'Mushrooms can give the hero powers',
            'It features a princess and a turtle-like villain',
            'It was released for Nintendo hardware in 1985',
            'Players travel through multiple levels',
        ],
    },
    {
        "id": 'among_us',
        "name": 'Among Us',
        "aliases": ['amongus'],
        "category": 'gaming',
        "facts": [
            'It is a multiplayer social deduction video game',
            'Players are divided into crewmates and impostors',
            'Players perform tasks',
            'Some players secretly sabotage the group',
            'Players can call meetings and vote',
            'It was developed by InnerSloth',
            'It features small colourful characters wearing spacesuits',
        ],
    },
])


BY_ID = {secret["id"]: secret for secret in SECRETS}

class BadMove(Exception):
    pass

def check_move(state: dict, turn: dict):
    if state.get("status") in ("won", "lost") or state.get("used", 0) >= MAX_QUESTIONS:
        raise BadMove("Game Over. Start a new one.")
    action = turn.get("action")
    if action not in ("ask", "guess", "hint"):
        raise BadMove("Choose ask, guess, or hint.")
    if action == "hint":
        if state.get("hinted"):
            raise BadMove("You have already used your hint.")
        if state.get("used", 0) < HINT_AFTER:
            raise BadMove(f"A hint unlocks after {HINT_AFTER} questions.")

def clean_move(turn: dict):
    move = {"action": turn["action"]}
    if move["action"] in ("ask", "guess"):
        text = turn.get("text")
        if not isinstance(text, str):
            raise BadMove("Type a question or guess.")
        move["text"] = clean_line(text)
    return move

def pick_secret():
    return secrets.choice(SECRETS)["id"]

def clean_line(text:str):
    text = clean_text(text)
    if not 2 <= len(text) <= MAX_LINE:
        raise BadMove(f"Type between 2 and {MAX_LINE} characters.")
    return text

def normal(text:str):
    text = " ".join(re.findall(r"[a-z]+", text.lower()))
    return re.sub(r"^(a|an|the) ", "", text)

def is_correct(secret_id:str, guess:str):
    secret = BY_ID[secret_id]
    return normal(guess) in {normal(name) for name in [secret["name"], *secret["aliases"]]}

def mentions_secret(secret_id:str, text:str):
    secret = BY_ID[secret_id]
    normalized = normal(text).replace(" ", "")
    return any(normal(name).replace(" ", "") in normalized for name in [secret["name"], *secret["aliases"]])

_PRACTICE_WORDS = {
    variant: standard
    for standard, variants in {
        "be": "is are was were",
        "have": "has had",
        "big": "large huge enormous",
        "grey": "gray",
        "live": "lives lived reside resides resided",
        "eat": "eats ate eaten",
        "fly": "flies flew",
        "swim": "swims swam swimming",
        "walk": "walks walked",
        "lay": "lays laid",
        "contain": "contains contained",
        "include": "includes included",
        "wear": "wears wore worn",
        "locate": "located situated",
        "wrap": "wrapped",
        "serve": "served serves",
        "provide": "provides provided",
        "protect": "protects protected",
        "originate": "originated originates",
        "call": "calls called",
        "use": "uses used",
        "make": "makes made",
        "cook": "cooks cooked",
        "feature": "features featured",
        "build": "builds built",
        "craft": "crafts crafted",
        "mine": "mines mined",
        "jump": "jumps jumped",
        "trunk": "trunks",
        "leg": "legs",
        "ear": "ears",
        "wheel": "wheels",
        "heart": "hearts",
        "arm": "arms",
        "wing": "wings",
        "leaf": "leaves",
        "plant": "plants",
        "egg": "eggs",
        "feather": "feathers",
        "topping": "toppings",
        "string": "strings",
        "animal": "animals",
        "meme": "memes",
        "figure": "figures",
        "character": "characters",
        "game": "games videogame videogames",
        "place": "places",
        "object": "objects",
        "item": "items",
        "food": "foods",
        "fish": "fishes",
        "clothing": "clothes",
    }.items()
    for variant in variants.split()
}
_PRACTICE_WORDS.update({word: str(number) for number, word in enumerate(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
)})
_PRACTICE_PHRASES = (
    ("go online", "connect to internet"),
    ("access internet", "connect to internet"),
    ("telephone call", "phone call"),
    ("located at", "located in"),
    ("come from", "originate in"),
    ("land dwelling", "live on land"),
    ("internet meme", "meme"),
    ("video game", "game"),
    ("keep you dry", "protect from rain"),
    ("be use for protection from rain", "protect from rain"),
)
_PRACTICE_CATEGORY = {
    "animal": ("animal",),
    "fictional character": ("fictional character", "fictional"),
    "food": ("food", "edible"),
    "gaming": ("game",),
    "meme": ("meme",),
    "object": ("object",),
    "place": ("place", "location"),
    "public figure": ("public figure", "real person"),
}
_PRACTICE_SUBJECT = r"(it|he|she|they|this|players)"
_PRACTICE_QUESTION = re.compile(rf"(is|are|was|were|do|does|did|can|has|have)( not)? {_PRACTICE_SUBJECT} (.+)")
_PRACTICE_FACT = re.compile(r"(it|he|she|they|players|(?:some|many) (?:versions|varieties|species|players)) (.+)")
_PRACTICE_NOT_ALL = re.compile(r"not all (versions|varieties|species|players) (.+)")
_PRACTICE_FREQUENCY = {"sometimes", "often", "usually", "commonly", "typically", "frequently"}
_PRACTICE_COUNTS = re.compile(r"have ([0-9]+) (leg|arm|heart|wheel|wing|string)")
_PRACTICE_OPPOSITES = (
    {"be animal", "be vehicle"},
    {"be real person", "be fictional character"},
)
_PRACTICE_IMPLICATIONS = {
    "swim underwater": "swim",
    "be excellent swimmer": "swim",
    "be big wild cat": "be cat",
}

def _practice_words(text: str):
    text = text.lower().replace("’", "'").strip()
    text = re.sub(r"\bcan(?:not|'t)\b", "can not", text)
    text = re.sub(r"\b(does|do|did|is|are|was|were|has|have)n't\b", r"\1 not", text)
    return " ".join(re.findall(r"[a-z]+|[0-9]+", text))

def _practice_claim(text: str):
    words = [_PRACTICE_WORDS.get(word, word) for word in text.split()
             if word not in {"a", "an", "the", "very", "extremely"}]
    negative = bool(words and words[0] == "not")
    if negative:
        words.pop(0)
    qualified = bool(words and words[0] == "may")
    can = bool(words and words[0] == "can")
    if qualified or can:
        words.pop(0)
    if words and words[0] == "not":
        negative = True
        words.pop(0)
    if words and words[0] in _PRACTICE_FREQUENCY:
        qualified = True
        words.pop(0)
    if len(words) > 1 and words[0] in {"be", "have"}:
        if words[1] in {"not", "no"}:
            negative = True
            words.pop(1)
        elif words[1] in _PRACTICE_FREQUENCY:
            qualified = True
            words.pop(1)
    if can and words and words[0] in {"be", "have", "include", "contain"}:
        qualified = True
    predicate = " ".join(words)
    for source, equivalent in _PRACTICE_PHRASES:
        predicate = re.sub(rf"\b{source}\b", equivalent, predicate)
    if predicate.startswith("be from "):
        predicate = "originate in " + predicate[8:]
    if predicate == "be live on land":
        predicate = "live on land"
    return predicate, negative, qualified, can

def _practice_facts(secret: dict, players: bool):
    if not players:
        for category in _PRACTICE_CATEGORY.get(secret["category"], ()):
            yield "be " + category, False, False
    for fact in secret["facts"]:
        parsed = _PRACTICE_FACT.fullmatch(_practice_words(fact))
        if not parsed:
            continue
        subject, statement = parsed.groups()
        if subject.endswith("players") != players:
            continue
        varied = subject.startswith(("some ", "many "))
        clauses = re.split(r" (?:that|who) | and (?=build |perform |vote |act )", statement)
        for clause in clauses:
            predicate, negative, qualified, _ = _practice_claim(clause)
            regions = re.fullmatch(r"live in ([a-z]+) or ([a-z]+)", predicate)
            if regions and not negative:
                for region in regions.groups():
                    yield "live in " + region, False, True
            else:
                yield predicate, negative, qualified or varied
                if not negative and predicate in _PRACTICE_IMPLICATIONS:
                    yield _PRACTICE_IMPLICATIONS[predicate], False, qualified or varied
                options = re.fullmatch(r"have ([a-z]+) or ([a-z]+) (.+)", predicate)
                if options and not negative:
                    first, second, noun = options.groups()
                    yield f"have {first} {noun}", False, True
                    yield f"have {second} {noun}", False, True

def _practice_conflicts(claim: str, fact: str):
    if any({claim, fact} == pair for pair in _PRACTICE_OPPOSITES):
        return True
    expected = _PRACTICE_COUNTS.fullmatch(claim)
    actual = _PRACTICE_COUNTS.fullmatch(fact)
    return bool(expected and actual and expected[2] == actual[2] and expected[1] != actual[1])

def practice_answer(secret_id: str, question: str):
    parsed = _PRACTICE_QUESTION.fullmatch(_practice_words(question))
    if not parsed:
        return "unclear"
    auxiliary, negated, subject, remainder = parsed.groups()
    if set(remainder.split()) & {"and", "or", "never", "only"}:
        return "unclear"
    always = "always" in remainder.split()
    not_always = remainder.startswith("not always ")
    remainder = re.sub(r"\balways\b", "", remainder).strip()
    if negated and remainder.startswith(("not ", "no ")):
        return "unclear"
    prefix = {"is": "be ", "are": "be ", "was": "be ", "were": "be ",
              "has": "have ", "have": "have ", "can": "can "}.get(auxiliary, "")
    claim, negative, qualified, can = _practice_claim(("not " if negated else "") + prefix + remainder)
    if not claim or qualified and not can:
        return "unclear"
    secret = BY_ID[secret_id]
    if always:
        if not can and (not negative or negated or not_always):
            for fact in secret["facts"]:
                counterexample = _PRACTICE_NOT_ALL.fullmatch(_practice_words(fact))
                if counterexample and (counterexample[1] == "players") == (subject == "players"):
                    predicate, fact_negative, _, _ = _practice_claim(counterexample[2])
                    if predicate == claim and not fact_negative:
                        return "yes" if negative else "no"
        return "unclear"
    evidence = set()
    for predicate, fact_negative, varied in _practice_facts(secret, subject == "players"):
        if predicate == claim:
            if varied:
                if not can:
                    evidence.add("sometimes")
                elif negative == fact_negative:
                    evidence.add("yes")
            else:
                evidence.add("yes" if negative == fact_negative else "no")
        elif not fact_negative and not varied and _practice_conflicts(claim, predicate):
            evidence.add("yes" if negative else "no")
    if len(evidence) == 1:
        return evidence.pop()
    return "unclear"

def fallback_hint(secret_id:str):
    secret = BY_ID[secret_id]
    category = _PRACTICE_CATEGORY.get(secret["category"], ())
    candidates = []
    for fact in secret["facts"]:
        clue = fact.strip().rstrip(".")
        predicate, _, _, _ = _practice_claim(_practice_words(clue))
        if not clue or mentions_secret(secret_id, clue):
            continue
        if any(re.search(rf"\b{phrase}\b", predicate) for phrase in category):
            continue
        candidates.append(clue)
    if not candidates:
        return "No extra clue is available."
    clue = min(candidates, key=lambda fact: (abs(len(fact.split()) - 8), fact.casefold()))
    return clue[0].upper() + clue[1:] + "."
