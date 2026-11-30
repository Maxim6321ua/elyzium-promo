import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path

from endstone import Player
from endstone.command import Command, CommandSender
from endstone.event import PlayerJoinEvent, PlayerQuitEvent, event_handler
from endstone.form import ActionForm, Dropdown, ModalForm, TextInput
from endstone.plugin import Plugin

from . import items as itemlib
from .db import REF_INVITEE, REF_INVITER, Code, Storage
from .i18n import T, tr  # noqa: F401

__all__ = ["PromoPlugin"]

ADMIN = "promo.admin"
CODE_RE = re.compile(r"^[A-Z0-9_\-]{3,32}$")
DAY = 86400


def pid(player: Player) -> str:
    return player.xuid or str(player.unique_id)


def fmt_time(ts: int | None) -> str:
    return "безстроково" if not ts else datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


class PromoPlugin(Plugin):
    prefix = "Promo"
    api_version = "0.11"
    soft_depend = ["ranks"]

    commands = {
        "promo": {
            "description": "ely.cmd.promo",
            "usages": ["/promo", "/promo <code: str>"],
            "permissions": ["promo.use"],
        },
        "promoadmin": {
            "description": "ely.cmd.promoadmin",
            "usages": [
                "/promoadmin",
                "/promoadmin create <code: str> [days: int] [max_hours: float] [need_rank: str] [deny_rank: str]",
                "/promoadmin additem <code: str>",
                "/promoadmin clearitems <code: str>",
                "/promoadmin refitem <who: str>",
                "/promoadmin delete <code: str>",
                "/promoadmin info <code: str>",
                "/promoadmin list",
                "/promoadmin log [target: str]",
            ],
            "permissions": ["promo.admin"],
        },
    }

    permissions = {
        "promo.use": {"description": "Використання промокодів", "default": True},
        "promo.admin": {
            "description": "Керування промокодами",
            "default": False,
            "children": {"promo.use": True},
        },
    }

    # ---- lifecycle ----

    def on_enable(self) -> None:
        self.save_default_config()
        cfg = self.config
        database = dict(cfg.get("database") or {})
        self.storage = Storage(Path(self.data_folder) / str(database.get("file", "promo.db")))

        ref = dict(cfg.get("referral") or {})
        self.ref_enabled = bool(ref.get("enabled", True))
        self.ref_max_hours = float(ref.get("max_hours_played", 5.0))
        brute = dict(cfg.get("bruteforce") or {})
        self.max_failures = int(brute.get("max_failures", 5))
        self.fail_cooldown = int(brute.get("cooldown_seconds", 120))
        self._failures: dict[str, tuple[int, float]] = {}  # xuid -> (count, blocked_until)

        self.register_events(self)
        self.get_command("promo").executor = self
        self.get_command("promoadmin").executor = self
        # playtime counter: +60s for every online player each minute
        self.server.scheduler.run_task(self, self._tick_playtime, delay=1200, period=1200)
        for player in self.server.online_players:
            self._on_join(player)

    def on_disable(self) -> None:
        self.server.scheduler.cancel_tasks(self)
        storage = getattr(self, "storage", None)
        if storage is not None:
            storage.close()

    def _tick_playtime(self) -> None:
        self.storage.add_playtime([pid(p) for p in self.server.online_players], 60)

    # ---- ranks integration ----

    def _rank_of(self, player: Player) -> str:
        try:
            ranks = self.server.plugin_manager.get_plugin("ranks")
            if ranks is None:
                return ""
            user = ranks.storage.users.get(pid(player))
            return user.group_id if user else ranks.ranks.default_rank
        except Exception:
            return ""

    # ---- events ----

    @event_handler
    def on_join(self, event: PlayerJoinEvent) -> None:
        self._on_join(event.player)

    @event_handler
    def on_quit(self, event: PlayerQuitEvent) -> None:
        self._failures.pop(pid(event.player), None)

    def _on_join(self, player: Player) -> None:
        xuid = pid(player)
        self.storage.touch_player(xuid, player.name)
        if self.ref_enabled and self.storage.referral_code_of(xuid) is None:
            base = hashlib.sha1(xuid.encode()).hexdigest()[:6].upper()
            self.storage.set_referral_code(xuid, player.name, f"REF-{base}")
        pending = self.storage.pop_pending(xuid)
        if pending:
            itemlib.give(player, [raw for raw, _ in pending])
            notes = {n for _, n in pending if n}
            player.send_message(tr(player, 'ely.promo.__init__.on_join.1') + (", ".join(notes) or tr(player, 'ely.promo.__init__.on_join.2')) + "§a.")

    # ---- redeeming ----

    def redeem(self, player: Player, raw_code: str) -> None:
        xuid = pid(player)
        now = time.time()
        count, until = self._failures.get(xuid, (0, 0.0))
        if until > now:
            player.send_message(tr(player, 'ely.promo.__init__.redeem.1', int(until - now)))
            return

        code = raw_code.strip().upper()
        ok = self._redeem_inner(player, code)
        if ok is False:
            count += 1
            until = now + self.fail_cooldown if count >= self.max_failures else 0.0
            if until:
                count = 0
            self._failures[xuid] = (count, until)
        elif ok is True:
            self._failures.pop(xuid, None)

    def _redeem_inner(self, player: Player, code: str) -> bool | None:
        """True - success, False - wrong code (counts toward brute-force limit), None - valid code but not applicable."""
        xuid = pid(player)
        owner = self.storage.referral_owner(code) if self.ref_enabled else None
        if owner is not None:
            return self._redeem_referral(player, code, owner)

        info = self.storage.get_code(code)
        if info is None:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.2'))
            return False
        if info.expires_at and info.expires_at < time.time():
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.3'))
            return None
        if self.storage.has_redeemed(code, xuid):
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.4'))
            return None
        if info.max_hours is not None and self.storage.playtime(xuid) / 3600 >= info.max_hours:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.5'))
            return None
        rank = self._rank_of(player)
        if info.required_rank and rank != info.required_rank:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.6'))
            return None
        if info.forbidden_rank and rank == info.forbidden_rank:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.6'))
            return None

        rewards = self.storage.items(code)
        self.storage.add_redemption(code, xuid, player.name)
        given = itemlib.give(player, rewards)
        player.send_message(tr(player, 'ely.promo.__init__.redeem_inner.1', code, given))
        self.logger.info(f"{player.name} активував промокод {code}")
        return True

    def _redeem_referral(self, player: Player, code: str, owner: tuple[str, str]) -> bool | None:
        xuid = pid(player)
        owner_xuid, owner_name = owner
        if owner_xuid == xuid:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_referral.2'))
            return None
        if self.storage.has_used_referral(xuid):
            player.send_message(tr(player, 'ely.promo.__init__.redeem_referral.3'))
            return None
        if self.storage.playtime(xuid) / 3600 >= self.ref_max_hours:
            player.send_message(tr(player, 'ely.promo.__init__.redeem_referral.4'))
            return None

        self.storage.add_referral_use(xuid, owner_xuid)
        self.storage.add_redemption(code, xuid, player.name)
        invitee_items = self.storage.items(REF_INVITEE)
        inviter_items = self.storage.items(REF_INVITER)
        given = itemlib.give(player, invitee_items)
        player.send_message(tr(player, 'ely.promo.__init__.redeem_referral.1', code, given))

        inviter = self.server.get_player(owner_name)
        if inviter is not None and pid(inviter) == owner_xuid:
            itemlib.give(inviter, inviter_items)
            inviter.send_message(tr(inviter, 'ely.promo.__init__.redeem_referral.5', player.name))
        else:
            for raw in inviter_items:
                self.storage.add_pending(owner_xuid, raw, tr(player, 'ely.promo.__init__.redeem_referral.6', player.name))
        self.logger.info(f"{player.name} активував реферальний код {code} ({owner_name})")
        return True

    # ---- commands ----

    def on_command(self, sender: CommandSender, command: Command, args: list[str]) -> bool:
        if command.name == "promo":
            return self._cmd_promo(sender, args)
        return self._cmd_admin(sender, args)

    def _cmd_promo(self, sender: CommandSender, args: list[str]) -> bool:
        if not isinstance(sender, Player):
            sender.send_message(tr(sender, 'ely.promo.__init__.cmd_promo.1'))
            return True
        if not args:
            own = self.storage.referral_code_of(pid(sender)) if self.ref_enabled else None
            text = tr(sender, 'ely.promo.__init__.cmd_promo.2')
            if own:
                text += tr(sender, 'ely.promo.__init__.cmd_promo.3', own)
            sender.send_message(text)
            return True
        self.redeem(sender, args[0])
        return True

    def _need_admin(self, sender: CommandSender) -> bool:
        if sender.has_permission(ADMIN):
            return True
        sender.send_message(tr(sender, 'ely.promo.__init__.need_admin.1'))
        return False

    def _cmd_admin(self, sender: CommandSender, args: list[str]) -> bool:
        if not self._need_admin(sender):
            return True
        sub = args[0].lower() if args else ""
        if sub == "":
            if isinstance(sender, Player):
                self.open_admin(sender)
            else:
                self._list(sender)
            return True
        if sub == "list":
            self._list(sender)
            return True
        if sub == "log":
            self._log(sender, args[1] if len(args) > 1 else None)
            return True
        if len(args) < 2:
            return False
        arg = args[1]
        if sub == "create":
            sender.send_message(self.create_code(sender, arg, args[2:]))
        elif sub == "delete":
            code = arg.upper()
            if self.storage.get_code(code) is None:
                sender.send_message(tr(sender, 'ely.promo.__init__.cmd_admin.1'))
            else:
                self.storage.delete_code(code)
                sender.send_message(tr(sender, 'ely.promo.__init__.delete.1', code))
        elif sub == "info":
            self._info(sender, arg.upper())
        elif sub == "clearitems":
            code = arg.upper()
            if self.storage.get_code(code) is None:
                sender.send_message(tr(sender, 'ely.promo.__init__.cmd_admin.1'))
            else:
                self.storage.clear_items(code)
                sender.send_message(tr(sender, 'ely.promo.__init__.cmd_admin.2', code))
        elif sub in ("additem", "refitem"):
            if not isinstance(sender, Player):
                sender.send_message(tr(sender, 'ely.promo.__init__.cmd_promo.1'))
                return True
            if sub == "refitem":
                who = arg.lower()
                if who not in ("inviter", "invitee"):
                    sender.send_message(tr(sender, 'ely.promo.__init__.cmd_admin.3'))
                    return True
                target = REF_INVITER if who == "inviter" else REF_INVITEE
            else:
                target = arg.upper()
                if self.storage.get_code(target) is None:
                    sender.send_message(tr(sender, 'ely.promo.__init__.cmd_admin.1'))
                    return True
            sender.send_message(self.add_held_item(sender, target))
        else:
            return False
        return True

    def create_code(self, sender: CommandSender, code: str, extra: list[str]) -> str:
        code = code.upper()
        if not CODE_RE.match(code):
            return tr(sender, 'ely.promo.__init__.create_code.2')
        if code.startswith("REF-") or code.startswith("@"):
            return tr(sender, 'ely.promo.__init__.create_code.3')
        if self.storage.get_code(code) is not None:
            return tr(sender, 'ely.promo.__init__.create_code.4')
        try:
            days = int(extra[0]) if len(extra) > 0 else 0
            max_hours = float(extra[1]) if len(extra) > 1 else 0.0
        except ValueError:
            return tr(sender, 'ely.promo.__init__.create_code.5')
        need = extra[2].lower() if len(extra) > 2 and extra[2] != "-" else None
        deny = extra[3].lower() if len(extra) > 3 and extra[3] != "-" else None
        self.storage.create_code(
            Code(
                code,
                int(time.time()) + days * DAY if days > 0 else None,
                max_hours if max_hours > 0 else None,
                need,
                deny,
                sender.name,
                int(time.time()),
            )
        )
        return tr(sender, 'ely.promo.__init__.create_code.1', code, code)

    def add_held_item(self, player: Player, target: str) -> str:
        item = player.inventory.item_in_main_hand
        if item is None or item.type.id == "minecraft:air":
            return tr(player, 'ely.promo.__init__.add_held_item.2')
        raw = itemlib.serialize(item)
        self.storage.add_item(target, raw)
        return tr(player, 'ely.promo.__init__.add_held_item.1', itemlib.describe(raw), target)

    def _list(self, sender: CommandSender) -> None:
        codes = self.storage.list_codes()
        if not codes:
            sender.send_message(tr(sender, 'ely.promo.__init__.list.1'))
            return
        lines = [tr(sender, 'ely.promo.__init__.list.2')]
        for c in codes:
            lines.append(tr(sender, 'ely.promo.__init__.list.3', c.code, self.storage.redemption_count(c.code), fmt_time(c.expires_at)))
        sender.send_message("\n".join(lines))

    def _info_text(self, code: str) -> str | None:
        c = self.storage.get_code(code)
        if c is None:
            return None
        items = [itemlib.describe(r) for r in self.storage.items(code)]
        return (
            f"§l{c.code}§r\n"
            f"§7Діє до: §f{fmt_time(c.expires_at)}\n"
            f"§7Макс. годин гри: §f{c.max_hours if c.max_hours is not None else 'без обмежень'}\n"
            f"§7Потрібний ранг: §f{c.required_rank or '-'}§7, заборонений: §f{c.forbidden_rank or '-'}\n"
            f"§7Активацій: §f{self.storage.redemption_count(code)}\n"
            f"§7Створив: §f{c.created_by or '-'}\n"
            f"§7Предмети: §f{', '.join(items) or 'немає'}"
        )

    def _info(self, sender: CommandSender, code: str) -> None:
        text = self._info_text(code)
        sender.send_message(text or tr(sender, 'ely.promo.__init__.cmd_admin.1'))

    def _log(self, sender: CommandSender, target: str | None) -> None:
        rows = self.storage.log(target)
        if not rows:
            sender.send_message(tr(sender, 'ely.promo.__init__.log.1'))
            return
        lines = [tr(sender, 'ely.promo.__init__.log.2')]
        for r in rows:
            lines.append(f"§7{fmt_time(r['at'])} §f{r['name']} §8-> §e{r['code']}")
        sender.send_message("\n".join(lines))

    # ---- admin forms ----

    def open_admin(self, player: Player) -> None:
        form = ActionForm(title=T('ely.promo.__init__.open_admin.1'), content=T('ely.promo.__init__.open_admin.2'))
        form.add_button(T('ely.promo.__init__.open_admin.3'), icon="textures/ui/confirm", on_click=self.open_create)
        form.add_button(T('ely.promo.__init__.open_admin.4'), on_click=self.open_ref_rewards)
        for c in self.storage.list_codes():
            form.add_button(T('ely.promo.__init__.open_admin.6', c.code, self.storage.redemption_count(c.code)),
                            on_click=lambda p, code=c.code: self.open_code(p, code))
        form.add_button(T('ely.promo.__init__.open_admin.5'), icon="textures/ui/cancel")
        player.send_form(form)

    def rank_choices(self) -> list[tuple[str, str]]:
        """(id, name) of all ranks from the ranks plugin, lowest first."""
        try:
            ranks = self.server.plugin_manager.get_plugin("ranks")
            return [(g.id, g.name) for g in ranks.storage.sorted_groups()] if ranks is not None else []
        except Exception:
            return []

    def open_create(self, player: Player) -> None:
        choices = self.rank_choices()
        names = [tr(player, 'ely.promo.__init__.open_create.8')] + [name for _, name in choices]

        def submit(p: Player, data: str) -> None:
            try:
                v = json.loads(data)
            except (TypeError, ValueError):
                return
            v = list(v) + [None] * (5 - len(v))

            def rank_id(index) -> str:
                i = int(index or 0)
                return choices[i - 1][0] if 0 < i <= len(choices) else "-"

            extra = [str(v[1] or "").strip() or "0", str(v[2] or "").strip() or "0", rank_id(v[3]), rank_id(v[4])]
            p.send_message(self.create_code(p, str(v[0] or "").strip(), extra))
            self.open_admin(p)

        player.send_form(
            ModalForm(
                title=T('ely.promo.__init__.open_create.1'),
                controls=[
                    TextInput(T('ely.promo.__init__.open_create.3'), "SUMMER26"),
                    TextInput(T('ely.promo.__init__.open_create.4'), "0", "0"),
                    TextInput(T('ely.promo.__init__.open_create.5'), "0", "0"),
                    Dropdown(T('ely.promo.__init__.open_create.6'), names, 0),
                    Dropdown(T('ely.promo.__init__.open_create.7'), names, 0),
                ],
                submit_button=T('ely.promo.__init__.open_create.2'),
                on_submit=submit,
            )
        )

    def open_code(self, player: Player, code: str) -> None:
        text = self._info_text(code)
        if text is None:
            self.open_admin(player)
            return

        def add(p: Player) -> None:
            p.send_message(self.add_held_item(p, code))
            self.open_code(p, code)

        def clear(p: Player) -> None:
            self.storage.clear_items(code)
            self.open_code(p, code)

        def delete(p: Player) -> None:
            self.storage.delete_code(code)
            p.send_message(tr(p, 'ely.promo.__init__.delete.1', code))
            self.open_admin(p)

        form = ActionForm(title=code, content=text)
        form.add_button(T('ely.promo.__init__.open_code.1'), on_click=add)
        form.add_button(T('ely.promo.__init__.open_code.2'), on_click=clear)
        form.add_button(T('ely.promo.__init__.open_code.3'), on_click=delete)
        form.add_button(T('ely.promo.__init__.open_code.4'), on_click=self.open_admin)
        player.send_form(form)

    def open_ref_rewards(self, player: Player) -> None:
        inviter = [itemlib.describe(r) for r in self.storage.items(REF_INVITER)]
        invitee = [itemlib.describe(r) for r in self.storage.items(REF_INVITEE)]
        text = (
            tr(player, 'ely.promo.__init__.open_ref_rewards.6', ', '.join(inviter) or 'немає', ', '.join(invitee) or 'немає')
        )

        def add(target: str):
            def handler(p: Player) -> None:
                p.send_message(self.add_held_item(p, target))
                self.open_ref_rewards(p)
            return handler

        def clear(target: str):
            def handler(p: Player) -> None:
                self.storage.clear_items(target)
                self.open_ref_rewards(p)
            return handler

        form = ActionForm(title=T('ely.promo.__init__.open_ref_rewards.1'), content=text)
        form.add_button(T('ely.promo.__init__.open_ref_rewards.2'), on_click=add(REF_INVITER))
        form.add_button(T('ely.promo.__init__.open_ref_rewards.3'), on_click=add(REF_INVITEE))
        form.add_button(T('ely.promo.__init__.open_ref_rewards.4'), on_click=clear(REF_INVITER))
        form.add_button(T('ely.promo.__init__.open_ref_rewards.5'), on_click=clear(REF_INVITEE))
        form.add_button(T('ely.promo.__init__.open_code.4'), on_click=self.open_admin)
        player.send_form(form)
