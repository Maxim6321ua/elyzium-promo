# Промокоди — Elyzium

[English](README.md) · **Українська**

Промокоди з предметами, лімітами і реферальною системою.

## Можливості
- Промокоди з предметами, лімітами і реферальною системою.

## Встановлення
1. Відкрийте **Releases** праворуч і завантажте **`endstone_promo-1.0.0-py3-none-any.whl`** з останнього релізу.
2. Скопіюйте файл `.whl` у папку `plugins/` вашого сервера [Endstone](https://github.com/EndstoneMC/endstone).
3. Перезапустіть сервер. У консолі має з’явитися `Enabling promo`.

**Вимоги:** Endstone 0.11 або новіший, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Інші плагіни Elyzium
- **elyzium-ranks** — необов’язково, дає додаткові можливості

## Команди
| Команда | Що робить | Використання |
|---|---|---|
| `/promo` | Ввести промокод або подивитися свій реферальний код | `/promo`<br>`/promo <code: str>` |
| `/promoadmin` | Керування промокодами | `/promoadmin`<br>`/promoadmin create <code: str> [days: int] [max_hours: float] [need_rank: str] [deny_rank: str]`<br>`/promoadmin additem <code: str>`<br>`/promoadmin clearitems <code: str>`<br>`/promoadmin refitem <who: str>`<br>`/promoadmin delete <code: str>`<br>`/promoadmin info <code: str>`<br>`/promoadmin list`<br>`/promoadmin log [target: str]` |

## Дозволи
| Дозвіл | Що дає | За замовчуванням |
|---|---|---|
| `promo.use` | Використання промокодів | усі |
| `promo.admin` | Керування промокодами | ніхто (видати окремо) |

Дозволи видаються будь-яким плагіном дозволів (на Elyzium — [elyzium-ranks](https://github.com/Maxim6321ua/elyzium-ranks), `/rank`).

## Налаштування
Стандартний конфіг — `src/endstone_promo/config.toml`; під час першого запуску він копіюється в `plugins/promo/config.toml` у папці сервера (правити там, потім перезапуск). Розділи/опції верхнього рівня: `database`, `referral`, `bruteforce`.

## Мови
Усі тексти — ключі `ely.*`: гравець з українською мовою гри бачить українську, решта — англійську. Серверні тексти беруться з `lang.json`, вшитого у wheel. Форми й перекладні повідомлення чату перекладає клієнт, тож встановіть пак ресурсів **Elyzium Texts** — файл **`elyzium-texts.mcpack`** додано до кожного релізу цього плагіна (розпакуйте в `resource_packs/`, додайте у `world_resource_packs.json` і поставте `texturepack-required=true`; без нього гравці бачитимуть сирі ключі на кшталт `ely.arena.title`).

## Збірка з вихідників
```bash
pip install build
python -m build --wheel   # wheel з’явиться в dist/
```

## Автор і ліцензія
Автор — **[Maxim6321ua](https://github.com/Maxim6321ua)**, **[Timoxa Craft Studio (TCS)](https://timoxacraft.com)**.

Ліцензія [MIT](LICENSE): плагін можна використовувати, змінювати й поширювати, зокрема на серверах з донатом, якщо зберігати повідомлення про авторські права з іменем автора. Якщо робите форк чи свій плагін на основі цього — вкажіть Timoxa Craft Studio і дайте посилання на цей репозиторій.

---

## 💬 Спільнота

Бета-збірки, баг-репорти та голосування за нові функції:

[![Discord](https://discord.com/api/guilds/1461404933600444530/widget.png?style=banner2)](https://discord.gg/xTBa3JYG8n) [![Telegram](https://timoxacraft.com/live/telegram.png)](https://t.me/addonsmaxim)

[![YouTube](https://timoxacraft.com/live/youtube.png)](https://www.youtube.com/@TimoxaCraftStudio) [![TikTok](https://timoxacraft.com/live/tiktok.png)](https://www.tiktok.com/@timoxacraftstudio)

[![Website](https://timoxacraft.com/live/site.png)](https://timoxacraft.com)

Знайшли баг або маєте ідею? Напишіть нам — оновлення виходять завдяки вашим відгукам.

Створено **Timoxa Craft Studio (TCS)** · частина набору плагінів Elyzium Network.
