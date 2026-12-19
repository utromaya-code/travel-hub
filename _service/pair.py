"""One-time pairing for a new, dedicated bot. Run in a private terminal on the server."""
from getpass import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from urllib.request import Request, urlopen


def api(token, method, **body):
    request = Request('https://api.telegram.org/bot' + token + '/' + method,
                      json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=30) as reply:
            result = json.load(reply)
        if result.get('ok'):
            return result['result']
    except Exception:
        pass
    raise SystemExit('Нет ответа от Telegram. Проверьте токен, доступ к сети и использование бота.') from None


def recipient(update, code, owner):
    m = update.get('message', {})
    chat, author = m.get('chat', {}), m.get('from', {})
    if (chat.get('type') == 'private' and author.get('is_bot') is False
            and author.get('username', '').lower() == owner.lower()
            and chat.get('id') == author.get('id') and m.get('text') == '/start ' + code
            and re.fullmatch('[1-9][0-9]{2,19}', str(chat.get('id')))):
        return str(chat['id'])


def pair():
    os.umask(0o077)
    directory = Path(__file__).resolve().parent
    os.chdir(directory)
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise SystemExit('Запустите в личном терминале сервера.')
    if Path('.env').exists():
        raise SystemExit('Настройка уже существует, файл не перезаписан.')
    token = getpass('Токен нового выделенного бота из BotFather (ввод скрыт) ').strip()
    if not re.fullmatch(r'[0-9]+:[a-zA-Z0-9_-]{20,}', token):
        raise SystemExit('Проверьте формат токена.')
    owner = input('Ваше личное имя в Telegram, с @ или без него ').strip().lstrip('@')
    if not re.fullmatch('[a-zA-Z0-9_]{4,32}', owner):
        raise SystemExit('Нужно имя пользователя Telegram.')
    bot = api(token, 'getMe')['username']
    if api(token, 'getWebhookInfo').get('url'):
        raise SystemExit('У бота есть webhook. Используйте отдельного бота.')
    challenge = secrets.token_urlsafe(27)
    print(f'В течение пяти минут откройте под @{owner} и нажмите «Запустить». Ссылку не пересылайте.')
    print(f'https://t.me/{bot}?start={challenge}')
    deadline = time.monotonic() + 300
    offset = 0
    while time.monotonic() < deadline:
        for update in api(token, 'getUpdates', offset=offset, timeout=15, allowed_updates=['message']):
            offset = update['update_id'] + 1
            chat = recipient(update, challenge, owner)
            if not chat:
                continue
            password = getpass('Задайте пароль журнала из менеджера паролей (24–100 латинских букв, цифр, _ или -) ')
            if not re.fullmatch(r'[a-zA-Z0-9_-]{24,100}', password) or password != getpass('Повторите пароль '):
                raise SystemExit('Проверьте пароль. Настройка не сохранена.')
            with open('.env', 'x', encoding='utf-8') as f:
                f.write(f'CLUB_BOT_TOKEN={token}\nCLUB_CHAT_ID={chat}\nCLUB_PASSWORD={password}\n')
            print('Telegram привязан. Логин журнала club. Проверьте доставку тестовой заявки перед запуском.')
            return
    raise SystemExit('Время истекло. Запустите привязку повторно.')


if __name__ == '__main__':
    pair()
