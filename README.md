# VPf07 — Local AI Agent

Терминальный AI-агент на LangChain с подключением к LLM через [ProxyAPI](https://proxyapi.ru/).

## Требования

- **Python 3.11** (рекомендуется; Python 3.13+ может не работать со старыми версиями LangChain)
- Ключ API от [ProxyAPI](https://proxyapi.ru/)

### Установка Python 3.11 (Windows)

```powershell
winget install Python.Python.3.11
python3.11 --version
```

> Если Python 3.11 недоступен, можно использовать **3.12** (не 3.13+):
> `C:\Users\veden\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\python.exe`

## Быстрый старт

```powershell
cd D:\vibe-coding\VPf07

# Создать виртуальное окружение (Python 3.11)
python3.11 -m venv venv
.\venv\Scripts\Activate.ps1

# Установить зависимости
pip install -r requirements.txt

# Настроить переменные окружения
copy EnvExample .env
# Отредактируйте .env — вставьте ключ ProxyAPI в PROXY_API_KEY

# Запуск агента
python agent/run.py
```

## Переменные окружения

| Переменная | Описание |
|---|---|
| `PROXY_API_KEY` | Ключ ProxyAPI |
| `OPENAI_API_BASE` | `https://api.proxyapi.ru/openai/v1` |
| `OPENAI_MODEL` | Модель, например `gpt-4o-mini` |

## Возможности агента

### Обязательные инструменты

1. **web_search** — поиск в интернете (DuckDuckGo)
2. **http_request** — HTTP GET/POST запросы
3. **read_file / write_file** — чтение и запись файлов в проекте
4. **run_terminal_command** — безопасные команды терминала
5. **get_weather** — погода через Open-Meteo
6. **get_crypto_price** — курс криптовалют через CoinGecko
7. **save_conversation_summary** — сохранение контекста в `memory.json`

### Бонусные инструменты

8. **generate_qr_code** — генерация QR-кодов
9. **add_reminder / list_reminders** — напоминания

## Примеры запросов

```
Agent> Какая погода в Москве?
Agent> Сколько стоит bitcoin в usd?
Agent> Найди последние новости про Python
Agent> Прочитай файл agent/memory.json
Agent> Создай QR-код для https://example.com
Agent> Напомни 2026-05-30 10:00 позвонить маме
Agent> Покажи мои напоминания
Agent> exit
```

## Тестирование инструментов (без LLM)

```powershell
python test_tools.py
```

## Структура проекта

```
VPf07/
├── agent/
│   ├── agent.py          # ReAct-агент + память
│   ├── tools.py          # инструменты
│   ├── memory.json       # история диалога
│   ├── reminders.json    # напоминания
│   ├── qr/               # сгенерированные QR-коды
│   └── run.py            # CLI
├── requirements.txt
├── EnvExample
└── README.md
```

## ProxyAPI

Вместо прямого обращения к OpenAI агент использует ProxyAPI:

- Base URL: `https://api.proxyapi.ru/openai/v1`
- Ключ ProxyAPI передаётся в `PROXY_API_KEY`
- Совместим с официальным OpenAI SDK и LangChain

## Безопасность

- Файловые операции ограничены директорией проекта
- Терминальные команды — только из whitelist (dir, echo, python --version и т.д.)
- Деструктивные команды заблокированы
