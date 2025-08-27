import hashlib
import secrets
from typing import List


class Bip39Generator:
    """
    Генератор мнемонических фраз BIP39.

    Эта класс генерирует мнемонические фразы BIP39 из заданного списка слов.
    Он включает в себя функциональность для генерации энтропии, вычисления контрольной суммы
    и выбора слов из списка BIP39.
    """

    def __init__(self, bip39wordlist: List[str]):
        """
        Инициализирует генератор с заданным списком слов BIP39.

        Args:
            bip39wordlist (List[str]): Список слов BIP39, используемый для генерации мнемонической фразы.
        """
        self.bip39wordlist = bip39wordlist
        self.mnemonic = self._generate_mnemonic()  # Генерируем мнемоническую фразу при инициализации

    def _generate_mnemonic(self) -> str:
        """
        Генерирует мнемоническую фразу BIP39.

        Этот метод является сердцем класса.  Он генерирует энтропию, добавляет контрольную сумму
        и выбирает слова из списка BIP39 для создания мнемонической фразы.

        Returns:
            str: Сгенерированная мнемоническая фраза.
        """
        word_count = 12  # Количество слов в мнемонической фразе
        checksum_bit_count = word_count // 3  # Количество бит для контрольной суммы
        total_bit_count = word_count * 11  # Общее количество бит
        generated_bit_count = total_bit_count - checksum_bit_count  # Количество бит для энтропии

        entropy = self._generate_entropy(generated_bit_count)
        entropy_hash = self._get_hash(entropy)
        indices = self._pick_words(entropy, entropy_hash, checksum_bit_count)

        return self._words_from_indices(indices)

    def _generate_entropy(self, generated_bit_count: int) -> str:
        """
        Генерирует случайную энтропию заданной длины.

        Args:
            generated_bit_count (int): Количество бит энтропии для генерации.

        Returns:
            str: Сгенерированная энтропия в виде бинарной строки.
        """
        entropy = secrets.randbits(generated_bit_count)  # Генерируем случайное число
        return self._int_to_padded_binary(entropy, generated_bit_count)  # Преобразуем в бинарную строку

    def _get_hash(self, entropy: str) -> str:
        """
        Вычисляет SHA256 хеш от энтропии.

        Args:
            entropy (str): Энтропия в виде бинарной строки.

        Returns:
            str: SHA256 хеш энтропии в шестнадцатеричном формате.
        """
        generated_bit_count = len(entropy)
        generated_char_count = generated_bit_count // 4  # Количество символов в шестнадцатеричном представлении
        entropy_hex = self._binary_to_padded_hex(entropy, generated_char_count)

        entropy_hex_no_padding = entropy_hex[2:]  # Удаляем префикс "0x"
        entropy_bytearray = bytearray.fromhex(entropy_hex_no_padding)  # Преобразуем в массив байтов

        return hashlib.sha256(entropy_bytearray).hexdigest()  # Вычисляем хеш и возвращаем в hex-формате

    def _pick_words(self, entropy: str, entropy_hash: str, checksum_bit_count: int) -> List[int]:
        """
        Выбирает слова из списка BIP39 на основе энтропии и хеша.

        Args:
            entropy (str): Энтропия в виде бинарной строки.
            entropy_hash (str): SHA256 хеш энтропии в шестнадцатеричном формате.
            checksum_bit_count (int): Количество бит для контрольной суммы.

        Returns:
            List[int]: Список индексов, соответствующих словам в списке BIP39.
        """
        checksum_char_count = checksum_bit_count // 4  # Количество символов контрольной суммы в hex-формате
        bit = entropy_hash[0:checksum_char_count]  # Извлекаем контрольную сумму из хеша

        check_bit = int(bit, 16)  # Преобразуем в целое число
        checksum = self._int_to_padded_binary(check_bit, checksum_bit_count)  # Преобразуем в бинарную строку

        source = str(entropy) + str(checksum)  # Объединяем энтропию и контрольную сумму
        return [int(source[i:i + 11], 2) for i in range(0, len(source), 11)]  # Разбиваем на 11-битные индексы

    def _words_from_indices(self, indices: List[int]) -> str:
        """
        Преобразует список индексов в мнемоническую фразу.

        Args:
            indices (List[int]): Список индексов, соответствующих словам в списке BIP39.

        Returns:
            str: Мнемоническая фраза, состоящая из слов, выбранных из списка BIP39.
        """
        words = [self.bip39wordlist[i] for i in indices]  # Выбираем слова по индексам
        return ' '.join(words)  # Объединяем слова в строку

    def _int_to_padded_binary(self, num: int, padding: int) -> str:
        """
        Преобразует целое число в бинарную строку с заданным заполнением нулями.

        Args:
            num (int): Целое число для преобразования.
            padding (int): Желаемая длина бинарной строки (заполнение нулями слева).

        Returns:
            str: Бинарная строка с заполнением нулями.
        """
        return bin(num)[2:].zfill(padding)  # Преобразуем в бинарный вид и добавляем нули

    def _binary_to_padded_hex(self, binary: str, padding: int) -> str:
        """
        Преобразует бинарную строку в шестнадцатеричную строку с заданным заполнением нулями.

        Args:
            binary (str): Бинарная строка для преобразования.
            padding (int): Желаемая длина шестнадцатеричной строки (заполнение нулями слева).

        Returns:
            str: Шестнадцатеричная строка с заполнением нулями.
        """
        num = int(binary, 2)  # Преобразуем бинарную строку в целое число
        return '0x{0:0{1}x}'.format(num, padding)  # Преобразуем в hex-формат и добавляем нули
