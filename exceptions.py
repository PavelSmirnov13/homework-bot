class BotError(Exception):
    """Базовый класс для всех ошибок бота."""

    pass


class MissingTokensError(BotError):
    """Вызывается, если отсутствуют обязательные переменные окружения."""

    def __init__(self, missing_tokens):
        """Инициализация ошибки с перечнем отсутствующих токенов."""
        super().__init__(
            'Отсутствуют обязательные переменные окружения: '
            f'{", ".join(missing_tokens)}'
        )
        self.missing_tokens = missing_tokens


class APIConnectionError(BotError):
    """Возникает при проблемах с подключением к API."""

    def __init__(self, endpoint, error_message):
        """Инициализация ошибки с endpoint и сообщением."""
        super().__init__(
            f'Ошибка подключения к API {endpoint}: {error_message}'
        )
        self.endpoint = endpoint
        self.error_message = error_message


class APIResponseError(BotError):
    """Ошибка, если API вернуло некорректный ответ."""

    def __init__(self, message):
        """Инициализация ошибки с сообщением."""
        super().__init__(f'Ошибка в ответе API: {message}')
        self.message = message

