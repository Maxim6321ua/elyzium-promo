# Promo Codes — Elyzium

**English** · [Українська](README.uk.md)

Promo codes with item rewards, limits and a referral system.

## Features
- Promo codes with item rewards, limits and a referral system.

## Installation
1. Open **Releases** on the right and download **`endstone_promo-1.0.0-py3-none-any.whl`** from the latest release.
2. Copy the `.whl` file into the `plugins/` folder of your [Endstone](https://github.com/EndstoneMC/endstone) server.
3. Restart the server. In the console you should see `Enabling promo`.

**Requirements:** Endstone 0.11 or newer, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Other Elyzium plugins
- **elyzium-ranks** — optional, enables extra features

## Commands
| Command | What it does | Usage |
|---|---|---|
| `/promo` | Enter a promo code or see your referral code | `/promo`<br>`/promo <code: str>` |
| `/promoadmin` | Manage promo codes | `/promoadmin`<br>`/promoadmin create <code: str> [days: int] [max_hours: float] [need_rank: str] [deny_rank: str]`<br>`/promoadmin additem <code: str>`<br>`/promoadmin clearitems <code: str>`<br>`/promoadmin refitem <who: str>`<br>`/promoadmin delete <code: str>`<br>`/promoadmin info <code: str>`<br>`/promoadmin list`<br>`/promoadmin log [target: str]` |

## Permissions
| Permission | Gives | Default |
|---|---|---|
| `promo.use` | Use promo codes | everyone |
| `promo.admin` | Manage promo codes | nobody (grant it) |

Grant permissions with any permission plugin (on Elyzium: [elyzium-ranks](https://github.com/Maxim6321ua/elyzium-ranks), `/rank`).

## Configuration
The default config is `src/endstone_promo/config.toml`; on first start it is copied to `plugins/promo/config.toml` in the server folder (edit it there, then restart). Comments in the file are in Ukrainian. Top-level sections/options: `database`, `referral`, `bruteforce`.

## Languages
Every text is a lang key `ely.*`: players whose game is in Ukrainian see Ukrainian, everyone else sees English. Server-side texts use the `lang.json` bundled in the wheel. Forms and translatable chat messages are translated by the client, so install the **Elyzium Texts** resource pack from [elyzium-i18n](https://github.com/Maxim6321ua/elyzium-i18n) (without it players see raw keys like `ely.arena.title`).

## Building from source
```bash
pip install build
python -m build --wheel   # the wheel appears in dist/
```

---

## 💬 Community

Beta builds, bug reports and voting on new features:

[![Discord](https://discord.com/api/guilds/1461404933600444530/widget.png?style=banner2)](https://discord.gg/xTBa3JYG8n) [![Telegram](https://timoxacraft.com/live/telegram.png)](https://t.me/addonsmaxim)

[![YouTube](https://timoxacraft.com/live/youtube.png)](https://www.youtube.com/@TimoxaCraftStudio) [![TikTok](https://timoxacraft.com/live/tiktok.png)](https://www.tiktok.com/@timoxacraftstudio)

[![Website](https://timoxacraft.com/live/site.png)](https://timoxacraft.com)

Found a bug or have an idea? Leave a comment — updates are driven by your feedback.

Made by **Timoxa Craft Studio (TCS)** · part of the Elyzium Network plugin set.
