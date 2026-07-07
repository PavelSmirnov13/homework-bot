import logging
import sys
import time
from http import HTTPStatus
import os

import requests
import telebot
from dotenv import load_dotenv

from exceptions import (
    MissingTokensError,
    APIConnectionError,
    APIResponseError,
)

load_dotenv()

MAX_HOMEWORK_NAME_LENGTH = 256
ELLIPSIS = '...'

PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}

HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.'
}


def check_tokens():
    """Проверяет доступность обязательных переменных окружения."""
    tokens = {
        'PRACTICUM_TOKEN': PRACTICUM_TOKEN,
        'TELEGRAM_TOKEN': TELEGRAM_TOKEN,
        'TELEGRAM_CHAT_ID': TELEGRAM_CHAT_ID,
    }
    missing = [k for k, v in tokens.items() if not v or str(v).strip() == '']
    if missing:
        logging.critical(
            f'Отсутствуют переменные окружения: {", ".join(missing)}'
        )
        raise MissingTokensError(missing)


def send_message(bot, message):
    """Отправляет сообщение в Telegram чат."""
    try:
        bot.send_message(TELEGRAM_CHAT_ID, message)
        if len(message) <= 100:
            logging.debug(f'Отправлено: {message}')
        else:
            logging.debug(f'Отправлено (обрезано): {message[:50]}...')
        return True
    except (
        telebot.apihelper.ApiException,
        requests.exceptions.RequestException,
    ) as error:
        logging.error(f'Ошибка при отправке сообщения: {error}')
        return False


def get_api_answer(timestamp):
    """Делает запрос к API Яндекс Практикума."""
    try:
        response = requests.get(
            ENDPOINT,
            headers=HEADERS,
            params={'from_date': timestamp},
        )
    except requests.exceptions.RequestException as error:
        raise APIConnectionError(ENDPOINT, str(error)) from error
    if response.status_code != HTTPStatus.OK:
        raise APIResponseError(f'Код ответа API: {response.status_code}')
    return response.json()


def check_response(response):
    """Проверяет ответ API на соответствие ожидаемому формату."""
    if not isinstance(response, dict):
        raise TypeError(f'Ожидался dict, получен {type(response).__name__}')
    if 'homeworks' not in response:
        raise KeyError('Нет ключа homeworks')
    homeworks = response['homeworks']
    if not isinstance(homeworks, list):
        raise TypeError(f'Ожидался list, получен {type(homeworks).__name__}')
    return homeworks


def parse_status(homework):
    """Извлекает статус домашней работы из информации о ней."""
    if not isinstance(homework, dict):
        raise TypeError(f'Ожидался dict, получен {type(homework).__name__}')
    if 'homework_name' not in homework:
        raise KeyError('Нет ключа homework_name')
    if 'status' not in homework:
        raise KeyError('Нет ключа status')

    name = homework['homework_name']
    if len(name) > MAX_HOMEWORK_NAME_LENGTH:
        name = name[:MAX_HOMEWORK_NAME_LENGTH - len(ELLIPSIS)] + ELLIPSIS
    status = homework['status']

    if status not in HOMEWORK_VERDICTS:
        raise KeyError(f'Неизвестный статус: {status}')
    return (
        f'Изменился статус проверки работы "{name}". '
        f'{HOMEWORK_VERDICTS[status]}'
    )


def main():
    """Основная логика работы бота."""
    check_tokens()
    bot = telebot.TeleBot(TELEGRAM_TOKEN)
    timestamp = int(time.time())
    last_error = None

    while True:
        try:
            response = get_api_answer(timestamp)
            homeworks = check_response(response)

            if homeworks:
                all_sent = True
                for homework in homeworks:
                    message = parse_status(homework)
                    if not send_message(bot, message):
                        all_sent = False
                timestamp = response.get('current_date', timestamp)
                if all_sent:
                    last_error = None
                else:
                    logging.warning(
                        'Не все сообщения были отправлены,'
                        'но timestamp обновлён'
                    )
            else:
                logging.debug('Новых статусов нет')

        except Exception as error:
            logging.error(f'Сбой в работе программы: {error}')
            error_str = str(error)
            if error_str != str(last_error):
                send_message(bot, f'Сбой в работе программы: {error_str}')
                last_error = error
        finally:
            time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    try:
        main()
    except MissingTokensError:
        sys.exit(1)
    except Exception:
        logging.exception('Программа завершилась с ошибкой')
        sys.exit(1)
