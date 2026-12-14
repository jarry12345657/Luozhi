"""Global shortcuts. Keep the synchronous Windows hook free of I/O."""

import keyboard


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
        self.held = set()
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
        if event.event_type == keyboard.KEY_DOWN:
            if key in self.held:
                return key not in self.consumed
            self.held.add(key)
            if self.held == {"esc"} and self.recording():
                self.consumed.add(key)
                self.dispatch("cancel")
            elif "right alt" in self.held and self.actions:
                self.pending = self.actions.get(frozenset(self.held))
                if self.pending or self.held == {"right alt"}:
                    self.consumed.add(key)
            elif self.pending:
                self.pending = None
            return key not in self.consumed

        swallowed = key in self.consumed
        self.held.discard(key)
        self.consumed.discard(key)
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
