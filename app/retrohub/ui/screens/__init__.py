class Screen(object):
    """Tela da pilha de telas.

    opaque=False faz a tela de baixo continuar sendo desenhada (diálogos,
    teclado virtual). Os métodos on_* retornam True quando a tela precisa
    ser redesenhada.
    """
    opaque = True
    text_input = False

    def __init__(self, app):
        self.app = app

    def on_enter(self):
        pass

    def on_exit(self):
        pass

    def on_action(self, action):
        return False

    def on_release(self, action):
        return False

    def on_text(self, text):
        return False

    def on_devices_changed(self):
        return True

    def update(self, dt):
        """Retorna True enquanto houver animação em andamento."""
        return False

    def draw(self, g):
        pass

    def hints(self):
        return []


class Panel(object):
    """Conteúdo de uma aba da tela principal."""

    def __init__(self, screen):
        self.screen = screen
        self.app = screen.app

    def on_show(self):
        pass

    def on_action(self, action):
        return False

    def update(self, dt):
        return False

    def draw(self, g, x, y, w, h):
        pass

    def hints(self):
        return []
