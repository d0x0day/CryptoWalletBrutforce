import sys
import os
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from time import sleep

import requests
from mnemonic import Mnemonic
from bip32utils import BIP32Key, BIP32_HARDEN
from colorama import init, Fore, Style
from art import tprint

# Для изменения заголовка консоли в Windows
import ctypes

# Инициализация colorama для кроссплатформенной поддержки цветов
init()

# ==============================================================================
#  Настройки и константы
# ==============================================================================

class AppSettings:
    """
    Класс для хранения настроек приложения
    Используется как синглтон
    """

    SAVE_EMPTY_WALLETS = "y"  # Сохранять ли кошельки с нулевым балансом
    TOTAL_CHECKED = 0  # Общее количество проверенных кошельков
    WALLETS_WITH_BALANCE = 0  # Количество кошельков с положительным балансом
    WALLETS_WITHOUT_BALANCE = 0  # Количество кошельков с нулевым балансом
    PROXIES = []  # Список прокси
    CURRENT_PROXY_INDEX = 0  # Индекс текущего прокси в списке
    USE_PROXIES = False  # Использовать ли прокси

    # API endpoint для получения баланса кошелька
    BLOCKCHAIN_INFO_API_URL = 'https://blockchain.info/balance?active={}'

    # User-Agent для HTTP-запросов, для обхода блокировок
    USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

    # Файлы, из которых загружаются прокси
    PROXY_FILES = ['proxies.json']

    # URL для проверки интернет-соединения
    INTERNET_CHECK_URLS = ['https://www.google.com', 'http://1.1.1.1']


# Глобальная блокировка для защиты потокобезопасных операций
PRINT_LOCK = threading.Lock()

# ==============================================================================
#  Вспомогательные функции
# ==============================================================================

def check_internet_connection() -> bool:
    """
    Проверяет наличие интернет-соединения.

    Returns:
        bool: True, если соединение есть
    """
    try:
        for url in AppSettings.INTERNET_CHECK_URLS:
            try:
                requests.get(url, timeout=5)
                return True  # Если хотя бы один URL доступен, считаем, что интернет есть
            except requests.ConnectTimeout:
                continue  # Переходим к следующему URL, если текущий недоступен по таймауту
    except requests.ConnectionError:
        return False  # Нет соединения с интернетом

def load_proxies_from_file() -> list:
    """
    Загружает прокси-серверы из файлов (txt или json)

    Returns:
        list: Список прокси-серверов
    """
    proxies = []
    for file_name in AppSettings.PROXY_FILES:
        try:
            if os.path.exists(file_name):
                with open(file_name, 'r', encoding='utf-8') as f:
                    if file_name.endswith('.json'):
                        data = json.load(f)
                        proxies.extend(data.get('proxies', []))
                    else:
                        for line in f:
                            line = line.strip()
                            if line and not line.startswith('#'):
                                proxies.append(line)
                with PRINT_LOCK:
                    print(Fore.BLUE + f"Загружено {len(proxies)} прокси из {file_name}")
                    print(Fore.WHITE)
                return proxies  # Возвращаем прокси после успешной загрузки из первого найденного файла
        except Exception as e:
            with PRINT_LOCK:
                print(Fore.RED + Style.BRIGHT + f"Ошибка загрузки прокси из {file_name}: {e}" + Style.RESET_ALL)
                print(Fore.WHITE)
    return proxies  # Возвращаем пустой список, если ни один файл не удалось загрузить

def get_next_proxy() -> dict or None:
    """
    Получает следующий прокси-сервер из списка, обеспечивает циклическое использование прокси

    Returns:
        dict or None: Словарь с прокси для requests, либо None, если прокси не используются
    """
    if not AppSettings.PROXIES or not AppSettings.USE_PROXIES:
        return None

    AppSettings.CURRENT_PROXY_INDEX = (AppSettings.CURRENT_PROXY_INDEX + 1) % len(AppSettings.PROXIES)
    proxy_str = AppSettings.PROXIES[AppSettings.CURRENT_PROXY_INDEX]

    # Форматирование прокси в словарь, пригодный для requests
    if '://' in proxy_str:
        return {'http': proxy_str, 'https': proxy_str}
    else:
        return {'http': f'http://{proxy_str}', 'https': f'http://{proxy_str}'}

def test_proxy(proxy: dict) -> bool:
    """
    Проверяет работоспособность прокси-сервера

    Args:
        proxy (dict): Словарь с настройками прокси для requests

    Returns:
        bool: True, если прокси работает
    """
    try:
        test_url = "https://httpbin.org/ip"  # URL для проверки IP-адреса
        response = requests.get(test_url, proxies=proxy, timeout=10)
        if response.status_code == 200:
            with PRINT_LOCK:
                print(Fore.GREEN + f"Прокси работает: {proxy.get('http') or proxy.get('https')}")
                print(Fore.WHITE)
            return True
    except Exception:
        pass  # Игнорируем любые ошибки при проверке прокси
    return False

def get_balance(address: str) -> Decimal:
    """
    Получает баланс Bitcoin-кошелька, используя API blockchain.info

    Args:
        address (str): Адрес кошелька

    Returns:
        Decimal: Баланс кошелька в BTC, возвращает Decimal(0) при ошибке
    """
    max_retries = 3  # Максимальное количество попыток запроса
    for attempt in range(max_retries):
        try:
            proxy = get_next_proxy() if AppSettings.USE_PROXIES else None
            headers = {'User-Agent': AppSettings.USER_AGENT}
            url = AppSettings.BLOCKCHAIN_INFO_API_URL.format(address)

            try:
                response = requests.get(url, proxies=proxy, timeout=15, headers=headers)
                response.raise_for_status()  # Поднимает исключение для плохих статус-кодов 4xx, 5xx
            except requests.exceptions.RequestException as e:
                with PRINT_LOCK:
                    print(Fore.RED + f"Ошибка сети (попытка {attempt + 1}): {e}")
                    print(Fore.WHITE)
                sleep(2)  # Пауза перед повторной попыткой
                continue  # Переходим к следующей попытке

            data = response.json()
            if address in data:
                balance_satoshi = data[address]['final_balance']
                return Decimal(balance_satoshi) / Decimal(100000000)  # Преобразуем сатоши в BTC

            # Обработка ошибки 429 (Too Many Requests)
            if response.status_code == 429 and AppSettings.USE_PROXIES:
                with PRINT_LOCK:
                    print(Fore.YELLOW + Style.BRIGHT + "Получена ошибка 429 (Too Many Requests), меняем прокси..." + Style.RESET_ALL)
                    print(Fore.WHITE)
                continue  # Переходим к следующей итерации цикла, чтобы попробовать другой прокси

        except json.JSONDecodeError as e:
            with PRINT_LOCK:
                print(Fore.RED + f"Ошибка декодирования JSON: {e}")
                print(Fore.WHITE)
            break  # Прекращаем попытки, если не можем распарсить JSON

        except Exception as e:
            with PRINT_LOCK:
                print(Fore.RED + f"Неожиданная ошибка: {e}")
                print(Fore.WHITE)
            break  # Прекращаем попытки при любой другой ошибке

    return Decimal(0)  # Возвращаем 0 при неудаче после всех попыток

# ==============================================================================
#  Основные функции программы
# ==============================================================================

def setup_proxies():
    """
    Настраивает использование прокси-серверов: загружает список прокси и проверяет их работоспособность
    """
    AppSettings.PROXIES = load_proxies_from_file()  # Загружаем прокси из файлов

    if AppSettings.PROXIES:
        use_proxies = input(Fore.BLUE + "Использовать прокси? (y/n): ").lower()
        print(Fore.WHITE)
        AppSettings.USE_PROXIES = use_proxies == 'y'

        if AppSettings.USE_PROXIES:
            with PRINT_LOCK:
                print(Fore.BLUE + f"Включен режим прокси. Доступно: {len(AppSettings.PROXIES)} прокси")
                print(Fore.WHITE)

            # Тестируем первые несколько прокси в многопоточном режиме
            test_count = min(5, len(AppSettings.PROXIES))
            with PRINT_LOCK:
                print(Fore.BLUE + f"Тестируем первые {test_count} прокси...")
                print(Fore.WHITE)

            working_proxies = []
            with ThreadPoolExecutor(max_workers=test_count) as executor:
                future_to_proxy = {
                    executor.submit(test_proxy,
                                    {'http': f'http://{proxy}', 'https': f'http://{proxy}'}
                                    if '://' not in proxy else
                                    {'http': proxy, 'https': proxy}):
                        proxy for proxy in AppSettings.PROXIES[:test_count]
                }

                for future in as_completed(future_to_proxy):
                    proxy = future_to_proxy[future]
                    try:
                        if future.result():
                            working_proxies.append(proxy)
                    except Exception:
                        pass  # Обрабатываем исключения, возникшие в потоке

            AppSettings.PROXIES = working_proxies #Сохраняем только рабочие прокси
            with PRINT_LOCK:
                print(Fore.BLUE + f"Рабочих прокси: {len(working_proxies)}/{test_count}")
                print(Fore.WHITE)

        else:
            with PRINT_LOCK:
                print(Fore.BLUE + "Режим прокси отключен")
                print(Fore.WHITE)
    else:
        with PRINT_LOCK:
            print(Fore.BLUE + "Прокси не найдены. Работа без прокси.")
            print(Fore.WHITE)

def create_results_directory():
    """
    Создает директорию 'results', если она не существует
    """
    path = 'results'
    if not os.path.exists(path):
        os.makedirs(path)

class Bip39Generator:
    """
    Генератор мнемонических фраз BIP39
    """
    def __init__(self, dictionary: list):
        """
        Инициализирует генератор с заданным словарем

        Args:
            dictionary (list): Список слов для формирования мнемонической фразы
        """
        self.dictionary = dictionary

    def generate_mnemonic(self) -> str:
        """
        Генерирует случайную мнемоническую фразу BIP39

        Returns:
            str: Мнемоническая фраза
        """
        return ' '.join(random.choice(self.dictionary) for _ in range(12))

def derive_address_from_mnemonic(mnemonic_words: str) -> str:
    """
    Генерирует Bitcoin-адрес из мнемонической фразы BIP39

    Args:
        mnemonic_words (str): Мнемоническая фраза

    Returns:
        str: Bitcoin-адрес
    """
    try:
        mobj = Mnemonic("english")
        seed = mobj.to_seed(mnemonic_words)

        bip32_root_key_obj = BIP32Key.fromEntropy(seed)
        # Derivation path: m/44'/0'/0'/0/0 (стандартный путь для Bitcoin)
        bip32_child_key_obj = bip32_root_key_obj \
            .ChildKey(44 + BIP32_HARDEN) \
            .ChildKey(0 + BIP32_HARDEN) \
            .ChildKey(0 + BIP32_HARDEN) \
            .ChildKey(0) \
            .ChildKey(0)

        return bip32_child_key_obj.Address()  # Возвращаем Bitcoin-адрес
    except Exception as e:
        with PRINT_LOCK:
            print(Fore.RED + Style.BRIGHT + f"Ошибка при генерации адреса из мнемоники: {e}" + Style.RESET_ALL)
            print(Fore.WHITE)
        return None #Возвращаем None в случае ошибки

def wallet_check_worker():
    """
    Рабочая функция для потока, проверяющая баланс кошелька
    """
    generator = Bip39Generator(dictionary)

    os.system('cls' if os.name == 'nt' else 'clear')

    while True:
        try:
            mnemonic_words = generator.generate_mnemonic()
            address = derive_address_from_mnemonic(mnemonic_words)

            if address is None:
              continue #Если адрес не сгенерировался, переходим к следующей итерации

            balance = get_balance(address)

            with PRINT_LOCK:
                balance_display = balance if balance is not None else "Ошибка"
                print(Fore.WHITE + f'[d0x0day] Address: {address} | Balance: {balance_display} | Mnemonic: {mnemonic_words}')
                AppSettings.TOTAL_CHECKED += 1

                # Обновляем заголовок консоли
                if os.name == 'nt':
                    while True:
                        sleep(1)
                        title = f"Mining 2.0 [d0x0day] - С балансом: {AppSettings.WALLETS_WITH_BALANCE} - Всего проверок: {AppSettings.TOTAL_CHECKED}"
                        ctypes. windll.kernel32.SetConsoleTitleW(title)
                else:
                    while True:
                        sleep(1)
                        title = f"Mining 2.0 [d0x0day] - С балансом: {AppSettings.WALLETS_WITH_BALANCE} - Всего проверок: {AppSettings.TOTAL_CHECKED}"
                        sys.stdout.write(f'\033]0;{title}\007')
                        sys.stdout.flush()

            if balance > 0:
                save_wallet_to_file(address, balance, mnemonic_words, 'wet')
                with PRINT_LOCK:
                  print(Fore.GREEN + f"Найден кошелек с балансом: {address} | Balance: {balance}" + Style.RESET_ALL)
                AppSettings.WALLETS_WITH_BALANCE += 1
            elif AppSettings.SAVE_EMPTY_WALLETS == "y":
                save_wallet_to_file(address, balance, mnemonic_words, 'dry')
                AppSettings.WALLETS_WITHOUT_BALANCE += 1

        except Exception as e:
            with PRINT_LOCK:
                print(Fore.RED + Style.BRIGHT + f"Ошибка в wallet_check_worker: {e}" + Style.RESET_ALL)
                print(Fore.WHITE)
            continue

def save_wallet_to_file(address: str, balance: Decimal, mnemonic_words: str, wallet_type: str):
    """
    Сохраняет информацию о кошельке в файл

    Args:
        address (str): Адрес кошелька
        balance (Decimal): Баланс кошелька
        mnemonic_words (str): Мнемоническая фраза
        wallet_type (str): Тип кошелька ('wet' для кошельков с балансом, 'dry' для пустых)
    """
    filename = f'results/{wallet_type} [d0x0day].txt'
    try:
        with open(filename, 'a', encoding='utf-8') as f:
            f.write(f'[d0x0day] Address: {address} | Balance: {balance} | Mnemonic: {mnemonic_words}\n')
    except Exception as e:
        with PRINT_LOCK:
            print(Fore.RED + Style.BRIGHT + f"Ошибка при записи в файл {filename}: {e}" + Style.RESET_ALL)
            print(Fore.WHITE)

def get_bip39_dictionary() -> list:
    """
    Загружает словарь BIP39 из интернета или использует локальную копию при отсутствии соединения

    Returns:
        list: Список слов из словаря BIP39.
    """
    try:
        dictionary = requests.get(
            'https://raw.githubusercontent.com/bitcoin/bips/master/bip-0039/english.txt',
            timeout=10
        ).text.strip().split('\n')
        with PRINT_LOCK:
            print(Fore.GREEN)
            tprint("d0x0day")
            print(Fore.BLUE + f"Загружен словарь BIP39: {len(dictionary)} слов")
        return dictionary
    except Exception:
        with PRINT_LOCK:
            print(Fore.GREEN)
            tprint("d0x0day")
            print(Fore.RED + Style.BRIGHT + "Ошибка загрузки словаря, используем локальную копию" + Style.RESET_ALL)
            print(Fore.WHITE)
        # Локальная копия словаря BIP39 (в случае проблем с доступом к GitHub)
        return [
            "abandon", "ability", "able", "about", "above", "absent", "absorb", "abstract", "absurd", "abuse", "access",
            "accident", "account", "accuse", "achieve", "acid", "acoustic", "acquire", "across", "act", "action",
            "actor", "actress", "actual", "adapt", "add", "addict", "address", "adjust", "admit", "adult", "advance",
            "advice", "aerobic", "affair", "afford", "afraid", "again", "age", "agent", "agree", "ahead", "aim", "air",
            "airport", "aisle", "alarm", "album", "alcohol", "alert", "alien", "all", "alley", "allow", "almost",
            "alone", "alpha", "already", "also", "alter", "always", "amateur", "amazing", "among", "amount", "amused",
            "analyst", "anchor", "ancient", "anger", "angle", "angry", "animal", "ankle", "announce", "annual",
            "another", "answer", "antenna", "antique", "anxiety", "any", "apart", "apology", "appear", "apple",
            "approve", "april", "arch", "arctic", "area", "arena", "argue", "arm", "armed", "armor", "army", "around",
            "arrange", "arrest", "arrive", "arrow", "art", "artefact", "artist", "artwork", "ask", "aspect", "assault",
            "asset", "assist", "assume", "asthma", "athlete", "atom", "attack", "attend", "attitude", "attract",
            "auction", "audit", "august", "aunt", "author", "auto", "autumn", "average", "avocado", "avoid", "awake",
            "aware", "away", "awesome", "awful", "awkward", "axis", "baby", "bachelor", "bacon", "badge", "bag",
            "balance", "balcony", "ball", "bamboo", "banana", "banner", "bar", "barely", "bargain", "barrel", "base",
            "basic", "basket", "battle", "beach", "bean", "beauty", "because", "become", "beef", "before", "begin",
            "behave", "behind", "believe", "below", "belt", "bench", "benefit", "best", "betray", "better", "between",
            "beyond", "bicycle", "bid", "bike", "bind", "biology", "bird", "birth", "bitter", "black", "blade", "blame",
            "blanket", "blast", "bleak", "bless", "blind", "blood", "blossom", "blouse", "blue", "blur", "blush", "board",
            "boat", "body", "boil", "bomb", "bone", "bonus", "book", "boost", "border", "boring", "borrow", "boss",
            "bottom", "bounce", "box", "boy", "bracket", "brain", "brand", "brass", "brave", "bread", "breeze", "brick",
            "bridge", "brief", "bright", "bring", "brisk", "broccoli", "broken", "bronze", "broom", "brother", "brown",
            "brush", "bubble", "buddy", "budget", "buffalo", "build", "bulb", "bulk", "bullet", "bundle", "bunker",
            "burden", "burger", "burst", "bus", "business", "busy", "butter", "buyer", "buzz", "cabbage", "cabin",
            "cable", "cactus", "cage", "cake", "call", "calm", "camera", "camp", "can", "canal", "cancel", "candy",
            "cannon", "canoe", "canvas", "canyon", "capable", "capital", "captain", "car", "carbon", "card", "cargo",
            "carpet", "carry", "cart", "case", "cash", "casino", "castle", "casual", "cat", "catalog", "catch",
            "category", "cattle", "caught", "cause", "caution", "cave", "ceiling", "celery", "cement", "census",
            "century", "cereal", "certain", "chair", "chalk", "champion", "change", "chaos", "chapter", "charge",
            "chase", "chat", "cheap", "check", "cheek", "cheese", "chef", "cherry", "chest", "chicken", "chief", "child",
            "chimney", "choice", "choose", "chronic", "chuckle", "chunk", "churn", "cigar", "cinnamon", "circle",
            "citizen", "city", "civil", "claim", "clap", "clarify", "claw", "clay", "clean", "clerk", "clever", "click",
            "client", "cliff", "climb", "clinic", "clip", "clock", "clog", "close", "cloth", "cloud", "clown", "club",
            "clump", "cluster", "clutch", "coach", "coast", "coconut", "code", "coffee", "coil", "coin", "collect",
            "color", "column", "combine", "come", "comfort", "comic", "common", "company", "concert", "conduct",
            "confirm", "congress", "connect", "consider", "control", "convince", "cook", "cool", "copper", "copy",
            "coral", "core", "corn", "correct", "cost", "cotton", "couch", "country", "couple", "course", "cousin",
            "cover", "coyote", "crack", "cradle", "craft", "cram", "crane", "crash", "crater", "crawl", "crazy", "cream",
            "credit", "creek", "crew", "cricket", "crime", "crisp", "critic", "crop", "cross", "crouch", "crowd",
            "crucial", "cruel", "cruise", "crumble", "crunch", "crush", "cry", "crystal", "cube", "culture", "cup",
            "cupboard", "curious", "current", "curtain", "curve", "cushion", "custom", "cute", "cycle", "dad", "damage",
            "damp", "dance", "danger", "daring", "dark", "dash", "date", "daughter", "dawn", "day", "deal", "debate",
            "debris", "decade", "december", "decide", "decline", "decorate", "decrease", "deer", "defense", "define",
            "defy", "degree", "delay", "deliver", "demand", "demise", "denial", "dentist", "deny", "depart", "depend",
            "deposit", "depth", "deputy", "derive", "describe", "desert", "design", "desk", "despair", "destroy",
            "detail", "detect", "develop", "device", "devote", "diagram", "dial", "diamond", "diary", "dice", "diesel",
            "diet", "differ", "digital", "dignity", "dilemma", "dinner", "dinosaur", "direct", "dirt", "disagree",
            "discover", "disease", "dish", "dismiss", "disorder", "display", "distance", "divert", "divide", "divorce",
            "dizzy", "doctor", "document", "dog", "doll", "dolphin", "domain", "donate", "donkey", "donor", "door", "dose",
            "double", "dove", "draft", "dragon", "drama", "drastic", "draw", "dream", "dress", "drift", "drill", "drink",
            "drip", "drive", "drop", "drum", "dry", "duck", "dumb", "dune", "during", "dust", "dutch", "duty", "dwarf",
            "dynamic", "eager", "eagle", "early", "earn", "earth", "easily", "east", "easy", "echo", "ecology",
            "economy", "edge", "edit", "educate", "effort", "egg", "eight", "either", "elbow", "elder", "electric",
            "elegant", "element", "elephant", "elevator", "elite", "else", "embark", "embody", "embrace", "emerge",
            "emotion", "employ", "empower", "empty", "enable", "enact", "end", "endless", "endorse", "enemy", "energy",
            "enforce", "engage", "engine", "enhance", "enjoy", "enlist", "enough", "enrich", "enroll", "ensure", "enter",
            "entire", "entry", "envelope", "episode", "equal", "equip", "era", "erase", "erode", "erosion", "error",
            "erupt", "escape", "essay", "essence", "estate", "eternal", "ethics", "evidence", "evil", "evoke", "evolve",
            "exact", "example", "exceed", "excel", "exception", "excite", "exclude", "excuse", "execute", "exercise",
            "exhaust", "exhibit", "exile", "exist", "exit", "exotic", "expand", "expect", "expire", "explain", "expose",
            "express", "extend", "extra", "eye", "eyebrow", "fabric", "face", "faculty", "fade", "faint", "faith", "fall",
            "false", "fame", "family", "famous", "fan", "fancy", "fantasy", "farm", "fashion", "fat", "fatal", "father",
            "fatigue", "fault", "favorite", "feature", "february", "federal", "fee", "feed", "feel", "female", "fence",
            "festival", "fetch", "fever", "few", "fiber", "fiction", "field", "figure", "file", "film", "filter", "final",
            "find", "fine", "finger", "finish", "fire", "firm", "first", "fiscal", "fish", "fit", "fitness", "fix", "flag",
            "flame", "flash", "flat", "flavor", "flee", "flight", "flip", "float", "flock", "floor", "flower", "fluid",
            "flush", "fly", "foam", "focus", "fog", "foil", "fold", "follow", "food", "foot", "force", "foreign",
            "forest", "forget", "fork", "fortune", "forum", "forward", "fossil", "foster", "found", "fox", "fragile",
            "frame", "frequent", "fresh", "friend", "fringe", "frog", "front", "frost", "frown", "frozen", "fruit",
            "fuel", "fun", "funny", "furnace", "fury", "future", "gadget", "gain", "galaxy", "gallery", "game", "gap",
            "garage", "garbage", "garden", "garlic", "garment", "gas", "gasp", "gate", "gather", "gauge", "gaze",
            "general", "genius", "genre", "gentle", "genuine", "gesture", "ghost", "giant", "gift", "giggle", "ginger",
            "giraffe", "girl", "give", "glad", "glance", "glare", "glass", "glide", "glimpse", "globe", "gloom", "glory",
            "glove", "glow", "glue", "goat", "goddess", "gold", "good", "goose", "gorilla", "gospel", "gossip", "govern",
            "gown", "grab", "grace", "grain", "grant", "grape", "grass", "gravity", "great", "green", "grid", "grief",
            "grit", "grocery", "group", "grow", "grunt", "guard", "guess", "guide", "guilt", "guitar", "gun", "gym",
            "habit", "hair", "half", "hammer", "hamster", "hand", "happy", "harbor", "hard", "harsh", "harvest", "hat",
            "have", "hawk", "hazard", "head", "health", "heart", "heavy", "hedgehog", "height", "hello", "helmet", "help",
            "hen", "hero", "hidden", "high", "hill", "hint", "hip", "hire", "history", "hobby", "hockey", "hold", "hole",
            "holiday", "hollow", "home", "honey", "hood", "hope", "horn", "horror", "horse", "hospital", "host", "hotel",
            "hour", "hover", "hub", "huge", "human", "humble", "humor", "hundred", "hungry", "hunt", "hurdle", "hurry",
            "hurt", "husband", "hybrid", "ice", "icon", "idea", "identify", "idle", "ignore", "ill", "illegal", "illness",
            "image", "imitate", "immense", "immune", "impact", "impose", "improve", "impulse", "inch", "include", "income",
            "increase", "index", "indicate", "indoor", "industry", "infant", "inflict", "inform", "inhale", "inherit",
            "initial", "inject", "injury", "inmate", "inner", "innocent", "input", "inquiry", "insane", "insect", "inside",
            "inspire", "install", "intact", "interest", "into", "invest", "invite", "involve", "iron", "island", "isolate",
            "issue", "item", "ivory", "jacket", "jaguar", "jar", "jazz", "jealous", "jeans", "jelly", "jewel", "job", "join",
            "joke", "journey", "joy", "judge", "juice", "jump", "jungle", "junior", "junk", "just", "kangaroo", "keen",
            "keep", "ketchup", "key", "kick", "kid", "kidney", "kind", "kingdom", "kiss", "kit", "kitchen", "kite",
            "kitten", "kiwi", "knee", "knife", "knock", "know", "lab", "label", "labor", "ladder", "lady", "lake", "lamp",
            "language", "laptop", "large", "later", "latin", "laugh", "laundry", "lava", "law", "lawn", "lawsuit", "layer",
            "lazy", "leader", "leaf", "learn", "leave", "lecture", "left", "leg", "legal", "legend", "leisure", "lemon",
            "lend", "length", "lens", "leopard", "lesson", "letter", "level", "liar", "liberty", "library", "license",
            "life", "lift", "light", "like", "limb", "limit", "link", "lion", "liquid", "list", "little", "live", "lizard",
            "load", "loan", "lobster", "local", "lock", "logic", "lonely", "long", "loop", "lottery", "loud", "lounge",
            "love", "loyal", "lucky", "luggage", "lumber", "lunar", "lunch", "luxury", "lyrics", "machine", "mad",
            "magic", "magnet", "maid", "mail", "main", "major", "make", "mammal", "man", "manage", "mandate", "mango",
            "mansion", "manual", "maple", "marble", "march", "margin", "marine", "market", "marriage", "mask", "mass",
            "master", "match", "material", "math", "matrix", "matter", "maximum", "maze", "meadow", "mean", "measure",
            "meat", "mechanic", "medal", "media", "melody", "melt", "member", "memory", "mention", "menu", "mercy",
            "merge", "merit", "merry", "mesh", "message", "metal", "method", "middle", "midnight", "milk", "million",
            "mimic", "mind", "minimum", "minor", "minute", "miracle", "mirror", "misery", "miss", "mistake", "mix",
            "mixed", "mixture", "mobile", "model", "modify", "mom", "moment", "monitor", "monkey", "monster", "month",
            "moon", "moral", "more", "morning", "mosquito", "mother", "motion", "motor", "mountain", "mouse", "move"]

if __name__ == "__main__":
    # Проверка интернет-соединения
    if not check_internet_connection():
        print(Fore.RED + "Нет интернет-соединения! Программа не может работать.")
        exit(1)

    # Настройка прокси
    setup_proxies()
    
    # Создание директории для результатов
    create_results_directory()
    
    # Загрузка словаря BIP39
    dictionary = get_bip39_dictionary()
    
    # Настройка сохранения пустых кошельков
    AppSettings.SAVE_EMPTY_WALLETS = input(
        Fore.BLUE + "Сохранять кошельки с нулевым балансом? (y/n): "
    ).lower()
    print(Fore.WHITE)
    
    # Запрос количества потоков
    try:
        num_threads = int(input(Fore.BLUE + "Введите количество потоков: "))
        print(Fore.WHITE)
    except ValueError:
        num_threads = 10  # Значение по умолчанию
        print(Fore.YELLOW + f"Используется значение по умолчанию: {num_threads} потоков")
        print(Fore.WHITE)
    
    # Запуск потоков для проверки кошельков
    try:
        print(Fore.GREEN + "Запуск проверки кошельков..." + Style.RESET_ALL)
        
        threads = []
        for _ in range(num_threads):
            thread = threading.Thread(target=wallet_check_worker)
            thread.daemon = True
            thread.start()
            threads.append(thread)
    except KeyboardInterrupt:
        print(Fore.YELLOW + "\nПрограмма остановлена пользователем" + Style.RESET_ALL)