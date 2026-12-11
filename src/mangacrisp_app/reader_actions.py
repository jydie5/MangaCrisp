"""Qt-independent definitions for the reader's built-in actions and keys.

The reader keeps focus and modal handling in :mod:`viewer`.  This module only
describes the stable, shared vocabulary used by key dispatch, keycaps, and
shortcut help so those surfaces cannot quietly drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReaderAction:
    id: str
    label: str
    availability: str = "always"


@dataclass(frozen=True)
class ReaderBinding:
    action_id: str
    key: str
    modifiers: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ReaderHelpEntry:
    action_id: str | None
    template: str
    keys: str | None = None
    values: dict[str, str] | None = None


READER_ACTIONS = {
    action.id: action
    for action in (
        ReaderAction("next", "次へ"),
        ReaderAction("previous", "前へ"),
        ReaderAction("forward_one", "＋1"),
        ReaderAction("back_one", "−1"),
        ReaderAction("settings", "設定"),
        ReaderAction("original", "原画と比較"),
        ReaderAction("fullscreen", "全画面"),
        ReaderAction("layout", "見開き"),
        ReaderAction("help", "操作一覧"),
        ReaderAction("bookmark", "しおり", "bookmark_add"),
        ReaderAction("bookmarks", "しおり一覧", "bookmark_list"),
        ReaderAction("pages", "ページ一覧"),
        ReaderAction("zoom_in", "拡大"),
        ReaderAction("zoom_out", "縮小"),
        ReaderAction("fit", "全体に合わせる"),
        ReaderAction("width", "幅に合わせる"),
        ReaderAction("actual", "実寸"),
        ReaderAction("escape", "閉じる"),
    )
}


def action_label(action_id: str) -> str:
    return READER_ACTIONS[action_id].label


def is_action_available(action_id: str, available: frozenset[str]) -> bool:
    return READER_ACTIONS[action_id].availability in available


def _direction_keys(reading_direction: str) -> tuple[str, str]:
    return ("left", "right") if reading_direction == "rtl" else ("right", "left")


_KEY_NAMES = {
    "left": "←", "right": "→", "up": "↑", "down": "↓", "escape": "Esc",
    "space": "Space", "backspace": "Backspace", "question": "?",
    "plus": "+", "minus": "−", "equal": "=",
}


def binding_label(binding: ReaderBinding) -> str:
    name = _KEY_NAMES.get(binding.key, binding.key.upper())
    return "Shift+" + name if "shift" in binding.modifiers else name


def _display_keys(reading_direction: str, overrides=None) -> dict[str, list[str]]:
    """Use dispatch order; omit redundant Shift variants and the '=' alias of '+'."""
    labels: dict[str, list[str]] = {}
    for binding in effective_bindings(reading_direction, overrides):
        keys = labels.setdefault(binding.action_id, [])
        name = binding_label(binding)
        if "shift" in binding.modifiers and name.removeprefix("Shift+") in keys:
            continue
        if name == "=" and "+" in keys:
            continue
        keys.append(name)
    return labels


def action_keycap(action_id: str, reading_direction: str, overrides=None) -> str:
    return _display_keys(reading_direction, overrides)[action_id][0]


def reader_bindings(reading_direction: str) -> tuple[ReaderBinding, ...]:
    next_key, previous_key = _direction_keys(reading_direction)
    bindings = [
        ReaderBinding("zoom_in", "plus"),
        ReaderBinding("zoom_in", "plus", frozenset({"shift"})),
        ReaderBinding("zoom_in", "equal"),
        ReaderBinding("zoom_in", "equal", frozenset({"shift"})),
        ReaderBinding("zoom_out", "minus"),
        ReaderBinding("fit", "0"),
        ReaderBinding("width", "w"),
        ReaderBinding("actual", "1"),
        ReaderBinding("forward_one", next_key, frozenset({"shift"})),
        ReaderBinding("forward_one", "down", frozenset({"shift"})),
        ReaderBinding("back_one", previous_key, frozenset({"shift"})),
        ReaderBinding("back_one", "up", frozenset({"shift"})),
        ReaderBinding("next", next_key),
        ReaderBinding("next", "down"),
        ReaderBinding("next", "space"),
        ReaderBinding("next", "space", frozenset({"shift"})),
        ReaderBinding("previous", previous_key),
        ReaderBinding("previous", "up"),
        ReaderBinding("previous", "backspace"),
        ReaderBinding("previous", "backspace", frozenset({"shift"})),
        ReaderBinding("forward_one", "e"),
        ReaderBinding("forward_one", "e", frozenset({"shift"})),
        ReaderBinding("back_one", "q"),
        ReaderBinding("back_one", "q", frozenset({"shift"})),
        ReaderBinding("fullscreen", "f"),
        ReaderBinding("fullscreen", "f", frozenset({"shift"})),
        ReaderBinding("settings", "p"),
        ReaderBinding("settings", "p", frozenset({"shift"})),
        ReaderBinding("layout", "v"),
        ReaderBinding("layout", "v", frozenset({"shift"})),
        ReaderBinding("original", "o"),
        ReaderBinding("original", "o", frozenset({"shift"})),
        ReaderBinding("bookmarks", "b", frozenset({"shift"})),
        ReaderBinding("bookmark", "b"),
        ReaderBinding("pages", "t"),
        ReaderBinding("help", "h"),
        ReaderBinding("help", "h", frozenset({"shift"})),
        ReaderBinding("help", "question"),
        ReaderBinding("help", "question", frozenset({"shift"})),
        ReaderBinding("escape", "escape"),
        ReaderBinding("escape", "escape", frozenset({"shift"})),
    ]
    return tuple(bindings)


EDITABLE_ACTIONS = (
    "settings", "original", "fullscreen", "layout", "help", "bookmark",
    "bookmarks", "pages", "zoom_in", "zoom_out", "fit", "width", "actual",
)


class BindingConflict(ValueError):
    def __init__(self, first: str, second: str, key: str):
        self.first, self.second, self.key = first, second, key
        super().__init__(f"{first} / {second}: {key}")


def effective_bindings(direction: str, overrides: dict[str, str] | None = None) -> tuple[ReaderBinding, ...]:
    defaults = reader_bindings(direction)
    if not overrides:
        return defaults
    result = [item for item in defaults if item.action_id not in overrides]
    for action, value in overrides.items():
        if action not in EDITABLE_ACTIONS or not isinstance(value, str):
            raise ValueError("invalid shortcut")
        key = value.removeprefix("Shift+")
        if len(key) != 1 or not "A" <= key <= "Z":
            raise ValueError("expected A-Z or Shift+A-Z")
        result.append(ReaderBinding(action, key.lower(), frozenset({"shift"}) if value != key else frozenset()))
    seen = {}
    for item in result:
        chord = (item.key, item.modifiers)
        if chord in seen:
            raise BindingConflict(seen[chord], item.action_id, binding_label(item))
        seen[chord] = item.action_id
    return tuple(result)


def resolve_action(
    key: str,
    modifiers: frozenset[str],
    reading_direction: str,
    available: frozenset[str],
    overrides: dict[str, str] | None = None,
) -> str | None:
    for binding in effective_bindings(reading_direction, overrides):
        if (
            binding.key == key
            and binding.modifiers == modifiers
            and is_action_available(binding.action_id, available)
        ):
            return binding.action_id
    return None


def overlay_action_ids(available: frozenset[str], reading_direction: str) -> tuple[str, ...]:
    navigation = ("next", "previous", "forward_one", "back_one")
    if reading_direction != "rtl":
        navigation = ("previous", "next", "back_one", "forward_one")
    ids = [*navigation, "original", "settings", "fullscreen", "layout", "help"]
    ids.extend(action_id for action_id in ("bookmark", "bookmarks") if is_action_available(action_id, available))
    ids.append("pages")
    return tuple(ids)


def help_entries(reading_direction: str, available: frozenset[str], overrides=None) -> tuple[ReaderHelpEntry, ...]:
    labels = _display_keys(reading_direction, overrides)

    def row(action: str, template: str) -> ReaderHelpEntry:
        return ReaderHelpEntry(action, template, " / ".join(labels[action]))

    entries = [
        row("next", "{keys}: 次へ"),
        row("previous", "{keys}: 前へ"),
        row("forward_one", "{keys}: 1ページ進める"),
        row("back_one", "{keys}: 1ページ戻す"),
        row("fullscreen", "{keys}: 全画面表示/解除"),
        row("settings", "{keys}: 右設定パネル表示/非表示"),
        row("layout", "{keys}: 見開き/単ページを切り替え"),
        row("original", "{keys}: 原画/補正版を切り替え"),
        ReaderHelpEntry(
            None, "{fit}: 全体に合わせる / {width}: 幅に合わせる / {actual}: 実寸",
            values={key: labels[key][0] for key in ("fit", "width", "actual")},
        ),
        ReaderHelpEntry(
            None, "{keys}: 表示倍率を変更 / Ctrl/⌘+ホイール: 表示倍率を変更",
            " / ".join((labels["zoom_in"][0], labels["zoom_out"][0].replace("−", "-"))),
        ),
        row("bookmark", "{keys}: しおり追加"),
        row("bookmarks", "{keys}: しおり一覧"),
        row("pages", "{keys}: ページ一覧"),
        ReaderHelpEntry(None, "画面左右クリック: 次へ/前へ（読書方向に連動）"),
        ReaderHelpEntry(None, "Shift+画面左右クリック: 1ページ進む/戻す"),
        ReaderHelpEntry(None, "画面中央クリック: 操作ペインを表示/非表示"),
        ReaderHelpEntry(None, "右クリック: 前へ"),
        row("escape", "{keys}: 操作ペインを閉じる / 全画面解除 / 本棚へ戻る"),
        row("help", "{keys}: このヘルプを表示"),
    ]
    return tuple(entry for entry in entries if entry.action_id is None or is_action_available(entry.action_id, available))

