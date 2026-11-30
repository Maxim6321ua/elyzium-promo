import json

from endstone import Player
from endstone.inventory import ItemStack


def serialize(item: ItemStack) -> str:
    meta = item.item_meta
    data = {
        "type": item.type.id,
        "amount": item.amount,
        "data": item.data,
    }
    if meta is not None:
        if meta.has_display_name:
            data["name"] = meta.display_name
        if meta.has_lore:
            data["lore"] = list(meta.lore)
        if meta.has_damage:
            data["damage"] = meta.damage
        enchants = {e.id: lvl for e, lvl in meta.enchants.items()}
        if enchants:
            data["enchants"] = enchants
    return json.dumps(data, ensure_ascii=False)


def deserialize(raw: str) -> ItemStack | None:
    try:
        data = json.loads(raw)
        stack = ItemStack(data["type"], int(data.get("amount", 1)), int(data.get("data", 0)))
        meta = stack.item_meta
        if meta is not None:
            if "name" in data:
                meta.display_name = data["name"]
            if "lore" in data:
                meta.lore = list(data["lore"])
            if "damage" in data:
                meta.damage = int(data["damage"])
            for ench_id, level in (data.get("enchants") or {}).items():
                meta.add_enchant(ench_id, int(level), True)
            stack.set_item_meta(meta)
        return stack
    except Exception:
        return None


def describe(raw: str) -> str:
    try:
        data = json.loads(raw)
        text = f"{data['type']} x{data.get('amount', 1)}"
        if data.get("enchants"):
            text += " (зачаровано)"
        return text
    except Exception:
        return "?"


def give(player: Player, raws: list[str]) -> int:
    """Gives items; whatever does not fit drops at the player's feet. Returns the number of stacks given."""
    count = 0
    for raw in raws:
        stack = deserialize(raw)
        if stack is None:
            continue
        leftover = player.inventory.add_item(stack)
        for rest in leftover.values():
            player.dimension.drop_item(player.location, rest)
        count += 1
    return count
