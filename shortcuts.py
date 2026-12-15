"""Global shortcuts. Keep the synchronous Windows hook free of I/O."""

import ctypes

import keyboard


def _still_down(scan_code, name):
    """Check only previously held keys, and only when a new right Alt gesture starts."""
    user = ctypes.windll.user32
    # Left/right modifiers can share a scan code. Use the appropriate Windows VK.
    vk = {"left ctrl": 0xA2, "right ctrl": 0xA3, "alt": 0xA4, "left alt": 0xA4,
          "left windows": 0x5B, "right windows": 0x5C}.get(name)
    if not vk:
        vk = -scan_code if scan_code < 0 else user.MapVirtualKeyW(scan_code, 3)
    return bool(vk and user.GetAsyncKeyState(vk) & 0x8000)


def bindings(config):
    return {
        "toggle": config.hotkey_toggle,
        "start": config.hotkey_start,
        "stop": config.hotkey_stop,
        "edit": config.hotkey_edit_selection,
        "translate": config.hotkey_translate,
        "exit": config.hotkey_exit,
    }


class AltGestures:
    """Decide once on release, when no held modifier can affect Ctrl+C."""

    def __init__(self, actions, dispatch, recording):
        self.actions = actions
        self.dispatch = dispatch
        self.recording = recording
        self.held = {}
        # Keys suppressed on key-down must also be suppressed on key-up even
        # when the user releases Alt before the other key in the chord.
        self.consumed = set()
        self.pending = None

    def __call__(self, event):
        key = {54: "right shift", 57: "space", 1: "esc", 541: "right alt"}.get(
            event.scan_code, event.name or event.scan_code
        )
        if key in ("alt gr", "right menu"):
            key = "right alt"
        # Shift+1 may go down as "!" and up as "1". Match physical keys,
        # keeping same-scan left/right modifiers and keypad keys distinct.
        side = key if event.scan_code in (29, 56) else None
        physical = (event.scan_code, side, getattr(event, "is_keypad", False))
        if event.event_type == keyboard.KEY_DOWN:
            if physical in self.held:
                return physical not in self.consumed
            if key == "right alt" and self.actions and self.held:
                # Locking Windows or changing input desktops can lose a key-up.
                # Never dispatch an old gesture while recovering from it.
                for old, name in tuple(self.held.items()):
                    if not _still_down(old[0], name):
                        del self.held[old]
                        self.consumed.discard(old)
                        self.pending = None
            self.held[physical] = key
            if key == "esc" and len(self.held) == 1 and self.recording():
                self.consumed.add(physical)
                self.dispatch("cancel")
            elif "right alt" in self.held.values() and self.actions:
                self.pending = self.actions.get(frozenset(self.held.values()))
                if self.pending or len(self.held) == 1:
                    self.consumed.add(physical)
            elif self.pending:
                self.pending = None
            return physical not in self.consumed

        swallowed = physical in self.consumed
        self.held.pop(physical, None)
        self.consumed.discard(physical)
        if not self.held and self.pending:
            action, self.pending = self.pending, None
            self.dispatch(action)
        return not swallowed


def install(config, dispatch, recording):
    gestures = {}
    other = {}
    for action, value in bindings(config).items():
        if not value:
            continue
        keys = frozenset(key.strip().lower() for key in value.split("+"))
        if "right alt" in keys:
            gestures.setdefault(keys, action)
        else:
            other.setdefault(value.lower(), action)

    remove = [keyboard.hook(AltGestures(gestures, dispatch, recording), suppress=True)]
    try:
        for key, action in other.items():
            remove.append(keyboard.add_hotkey(key, dispatch, args=(action,), trigger_on_release=True, suppress=True))
    except Exception:
        for unregister in remove:
            unregister()
        raise
    return remove
