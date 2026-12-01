"""Entrada: teclado, SDL GameController e joystick bruto -> ações do RetroHub.

Ações: up, down, left, right, a, b, x, y, l1, r1, l2, r2, select, start.

Ordem de prioridade por controle:
1. Mapeamento bruto salvo pelo assistente "Configurar controle" (por GUID).
2. API GameController do SDL, se o controle tiver mapeamento conhecido.
3. Fallback genérico: hat 0 e eixos 0/1 viram direções (botões ficam sem ação
   até o assistente ser executado).
"""
import ctypes
import logging
import time

import sdl2

log = logging.getLogger("retrohub.input")

ACTIONS = ("up", "down", "left", "right", "a", "b", "x", "y",
           "l1", "r1", "l2", "r2", "select", "start")
DIRS = ("up", "down", "left", "right")

REPEAT_DELAY = 0.38
REPEAT_RATE = 0.075
AXIS_ON = int(0.55 * 32767)
AXIS_OFF = int(0.35 * 32767)

KEYMAP = {
    sdl2.SDLK_UP: "up", sdl2.SDLK_DOWN: "down", sdl2.SDLK_LEFT: "left", sdl2.SDLK_RIGHT: "right",
    sdl2.SDLK_RETURN: "a", sdl2.SDLK_KP_ENTER: "a", sdl2.SDLK_z: "a",
    sdl2.SDLK_ESCAPE: "b", sdl2.SDLK_BACKSPACE: "b", sdl2.SDLK_x: "b",
    sdl2.SDLK_c: "x", sdl2.SDLK_v: "y",
    sdl2.SDLK_q: "l1", sdl2.SDLK_e: "r1", sdl2.SDLK_1: "l2", sdl2.SDLK_3: "r2",
    sdl2.SDLK_SPACE: "start", sdl2.SDLK_TAB: "select",
}
# Com o teclado virtual aberto, letras viram texto; só estas teclas viram ação.
TEXT_KEYMAP = {
    sdl2.SDLK_UP: "up", sdl2.SDLK_DOWN: "down", sdl2.SDLK_LEFT: "left", sdl2.SDLK_RIGHT: "right",
    sdl2.SDLK_RETURN: "start", sdl2.SDLK_KP_ENTER: "start",
    sdl2.SDLK_ESCAPE: "select", sdl2.SDLK_BACKSPACE: "b",
}
CONTROLLER_MAP = {
    sdl2.SDL_CONTROLLER_BUTTON_A: "a", sdl2.SDL_CONTROLLER_BUTTON_B: "b",
    sdl2.SDL_CONTROLLER_BUTTON_X: "x", sdl2.SDL_CONTROLLER_BUTTON_Y: "y",
    sdl2.SDL_CONTROLLER_BUTTON_LEFTSHOULDER: "l1", sdl2.SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: "r1",
    sdl2.SDL_CONTROLLER_BUTTON_BACK: "select", sdl2.SDL_CONTROLLER_BUTTON_START: "start",
    sdl2.SDL_CONTROLLER_BUTTON_DPAD_UP: "up", sdl2.SDL_CONTROLLER_BUTTON_DPAD_DOWN: "down",
    sdl2.SDL_CONTROLLER_BUTTON_DPAD_LEFT: "left", sdl2.SDL_CONTROLLER_BUTTON_DPAD_RIGHT: "right",
}
HAT_BITS = {"up": sdl2.SDL_HAT_UP, "down": sdl2.SDL_HAT_DOWN,
            "left": sdl2.SDL_HAT_LEFT, "right": sdl2.SDL_HAT_RIGHT}


class Device(object):
    def __init__(self, index):
        self.joy = sdl2.SDL_JoystickOpen(index)
        if not self.joy:
            raise RuntimeError(sdl2.SDL_GetError().decode("utf-8", "replace"))
        self.iid = sdl2.SDL_JoystickInstanceID(self.joy)
        buf = ctypes.create_string_buffer(64)
        sdl2.SDL_JoystickGetGUIDString(sdl2.SDL_JoystickGetGUID(self.joy), buf, 64)
        self.guid = buf.value.decode("ascii", "replace")
        name = sdl2.SDL_JoystickName(self.joy)
        self.name = name.decode("utf-8", "replace") if name else "Controle"
        self.num_buttons = sdl2.SDL_JoystickNumButtons(self.joy)
        self.num_axes = sdl2.SDL_JoystickNumAxes(self.joy)
        self.num_hats = sdl2.SDL_JoystickNumHats(self.joy)
        self.ctrl = sdl2.SDL_GameControllerOpen(index) if sdl2.SDL_IsGameController(index) else None
        self.raw_map = None

    @property
    def mode(self):
        if self.raw_map:
            return "mapeamento próprio"
        if self.ctrl:
            return "GameController SDL"
        return "genérico (sem mapeamento)"

    def close(self):
        if self.ctrl:
            sdl2.SDL_GameControllerClose(self.ctrl)
        sdl2.SDL_JoystickClose(self.joy)


class InputManager(object):
    def __init__(self, config):
        self.config = config
        self.devices = {}          # instance id -> Device
        self.text_mode = False
        self.raw_listener = None   # callable(dev, kind, index, value) -> bool (True = consumir)
        self._held = set()         # (fonte, ação)
        self._repeat_action = None
        self._repeat_next = 0.0
        self._axis_state = {}      # (iid, kind, idx) -> valor anterior

    # ---------------------------------------------------------------- devices
    def add_device(self, index):
        try:
            dev = Device(index)
        except RuntimeError as e:
            log.warning("não abriu joystick %d: %s", index, e)
            return None
        dev.raw_map = self.config.get("joy_maps", {}).get(dev.guid)
        self.devices[dev.iid] = dev
        log.info("controle conectado: %s guid=%s botões=%d eixos=%d hats=%d modo=%s",
                 dev.name, dev.guid, dev.num_buttons, dev.num_axes, dev.num_hats, dev.mode)
        return dev

    def remove_device(self, iid):
        dev = self.devices.pop(iid, None)
        if dev:
            self._release_source_prefix(("j", iid))
            self._release_source_prefix(("c", iid))
            dev.close()
            log.info("controle removido: %s", dev.name)

    def set_raw_map(self, dev, entries):
        dev.raw_map = entries
        maps = dict(self.config.get("joy_maps", {}))
        maps[dev.guid] = entries
        self.config.set("joy_maps", maps)

    def devices_needing_mapping(self):
        return [d for d in self.devices.values() if not d.raw_map and not d.ctrl]

    # ---------------------------------------------------------------- state
    def is_held(self, action):
        return any(a == action for _, a in self._held)

    def _press(self, src, action, out):
        key = (src, action)
        if key in self._held:
            return
        already = self.is_held(action)
        self._held.add(key)
        if not already:
            out.append(("press", action))
            if action in DIRS:
                self._repeat_action = action
                self._repeat_next = time.monotonic() + REPEAT_DELAY

    def _release(self, src, action, out):
        key = (src, action)
        if key not in self._held:
            return
        self._held.discard(key)
        if not self.is_held(action):
            out.append(("release", action))
            if self._repeat_action == action:
                self._repeat_action = None

    def _release_source_prefix(self, prefix):
        for key in [k for k in self._held if k[0][:len(prefix)] == prefix]:
            self._held.discard(key)
        self._repeat_action = None

    def release_all(self):
        self._held.clear()
        self._repeat_action = None

    def next_repeat_in(self):
        if not self._repeat_action:
            return None
        return max(0.0, self._repeat_next - time.monotonic())

    def update(self):
        """Gera repetições de direção enquanto o botão segue pressionado."""
        if self._repeat_action and time.monotonic() >= self._repeat_next:
            self._repeat_next = time.monotonic() + REPEAT_RATE
            return [("press", self._repeat_action)]
        return []

    # ---------------------------------------------------------------- events
    def handle(self, ev):
        """Converte um SDL_Event em uma lista de (tipo, valor)."""
        out = []
        t = ev.type
        if t == sdl2.SDL_JOYDEVICEADDED:
            self.add_device(ev.jdevice.which)
            out.append(("devices", None))
        elif t == sdl2.SDL_JOYDEVICEREMOVED:
            self.remove_device(ev.jdevice.which)
            out.append(("devices", None))
        elif t in (sdl2.SDL_KEYDOWN, sdl2.SDL_KEYUP):
            self._key(ev, out)
        elif t == sdl2.SDL_TEXTINPUT:
            if self.text_mode:
                out.append(("text", ev.text.text.decode("utf-8", "replace")))
        elif t in (sdl2.SDL_JOYBUTTONDOWN, sdl2.SDL_JOYBUTTONUP):
            dev = self.devices.get(ev.jbutton.which)
            if dev:
                self._raw(dev, "button", ev.jbutton.button, 1 if t == sdl2.SDL_JOYBUTTONDOWN else 0, out)
        elif t == sdl2.SDL_JOYHATMOTION:
            dev = self.devices.get(ev.jhat.which)
            if dev:
                self._raw(dev, "hat", ev.jhat.hat, ev.jhat.value, out)
        elif t == sdl2.SDL_JOYAXISMOTION:
            dev = self.devices.get(ev.jaxis.which)
            if dev:
                self._raw(dev, "axis", ev.jaxis.axis, ev.jaxis.value, out)
        elif t in (sdl2.SDL_CONTROLLERBUTTONDOWN, sdl2.SDL_CONTROLLERBUTTONUP):
            dev = self.devices.get(ev.cbutton.which)
            if dev and not dev.raw_map and self.raw_listener is None:
                action = CONTROLLER_MAP.get(ev.cbutton.button)
                if action:
                    src = ("c", dev.iid, "b", ev.cbutton.button)
                    if t == sdl2.SDL_CONTROLLERBUTTONDOWN:
                        self._press(src, action, out)
                    else:
                        self._release(src, action, out)
        elif t == sdl2.SDL_CONTROLLERAXISMOTION:
            dev = self.devices.get(ev.caxis.which)
            if dev and not dev.raw_map and self.raw_listener is None:
                if ev.caxis.axis == sdl2.SDL_CONTROLLER_AXIS_LEFTX:
                    self._axis_dirs(("c", dev.iid, "a", 0), ev.caxis.value, "left", "right", out)
                elif ev.caxis.axis == sdl2.SDL_CONTROLLER_AXIS_LEFTY:
                    self._axis_dirs(("c", dev.iid, "a", 1), ev.caxis.value, "up", "down", out)
        return out

    def _key(self, ev, out):
        if ev.key.repeat:
            return
        sym = ev.key.keysym.sym
        action = (TEXT_KEYMAP if self.text_mode else KEYMAP).get(sym)
        if sym == sdl2.SDLK_F3 and ev.type == sdl2.SDL_KEYDOWN:
            out.append(("perf", None))
            return
        if not action:
            return
        src = ("k", sym)
        if ev.type == sdl2.SDL_KEYDOWN:
            self._press(src, action, out)
        else:
            self._release(src, action, out)

    def _axis_dirs(self, src, value, neg, pos, out):
        if value <= -AXIS_ON:
            self._release(src, pos, out)
            self._press(src, neg, out)
        elif value >= AXIS_ON:
            self._release(src, neg, out)
            self._press(src, pos, out)
        elif -AXIS_OFF < value < AXIS_OFF:
            self._release(src, neg, out)
            self._release(src, pos, out)

    def _raw(self, dev, kind, index, value, out):
        if self.raw_listener is not None:
            if self.raw_listener(dev, kind, index, value):
                return
        if dev.raw_map:
            self._apply_raw_map(dev, kind, index, value, out)
        elif not dev.ctrl:
            # Fallback genérico: só direções.
            if kind == "hat" and index == 0:
                src = ("j", dev.iid, "h", 0)
                for action, bit in HAT_BITS.items():
                    if value & bit:
                        self._press(src, action, out)
                    else:
                        self._release(src, action, out)
            elif kind == "axis" and index in (0, 1):
                neg, pos = ("left", "right") if index == 0 else ("up", "down")
                self._axis_dirs(("j", dev.iid, "a", index), value, neg, pos, out)

    def _apply_raw_map(self, dev, kind, index, value, out):
        for entry in dev.raw_map:
            if entry.get("type") != kind or entry.get("index") != index:
                continue
            action = entry.get("action")
            src = ("j", dev.iid, kind, index, entry.get("value", entry.get("sign", 0)))
            if kind == "button":
                if value:
                    self._press(src, action, out)
                else:
                    self._release(src, action, out)
            elif kind == "hat":
                if value & entry.get("value", 0):
                    self._press(src, action, out)
                else:
                    self._release(src, action, out)
            elif kind == "axis":
                v = value * entry.get("sign", 1)
                if v >= AXIS_ON:
                    self._press(src, action, out)
                elif v < AXIS_OFF:
                    self._release(src, action, out)
