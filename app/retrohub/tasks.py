"""Execução de tarefas em segundo plano.

Um único thread trabalhador (barato no A35) executa as funções enviadas.
O resultado volta para o thread da interface: o callback é enfileirado e o
loop principal é acordado com um evento SDL, então nenhuma tela é tocada
fora do thread da UI.
"""
import logging
import threading
import traceback

try:
    import queue
except ImportError:  # pragma: no cover
    import Queue as queue

log = logging.getLogger("retrohub.tasks")


class TaskRunner(object):
    def __init__(self, wake, name="retrohub-io"):
        self._wake = wake
        self._jobs = queue.Queue()
        self._done = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name=name)
        self._thread.daemon = True
        self._thread.start()

    def submit(self, fn, *args, **kwargs):
        """Executa fn(*args) no trabalhador; on_done(resultado) e on_error(exc) rodam na UI."""
        on_done = kwargs.pop("on_done", None)
        on_error = kwargs.pop("on_error", None)
        self._jobs.put((fn, args, on_done, on_error))

    def _loop(self):
        while True:
            job = self._jobs.get()
            if job is None:
                return
            fn, args, on_done, on_error = job
            try:
                result = fn(*args)
                self._done.put((on_done, result, None))
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ == "NetError":
                    log.info("tarefa %s: %s", getattr(fn, "__name__", fn), e)
                else:
                    log.error("tarefa %s falhou:\n%s", getattr(fn, "__name__", fn), traceback.format_exc())
                self._done.put((on_error, None, e))
            self._wake()

    def drain(self):
        """Chamado pelo loop da UI: executa os callbacks prontos. Retorna True se executou algo."""
        ran = False
        while True:
            try:
                cb, result, err = self._done.get_nowait()
            except queue.Empty:
                return ran
            ran = True
            if cb is None:
                continue
            try:
                cb(err if err is not None else result)
            except Exception:
                log.error("callback falhou:\n%s", traceback.format_exc())

    def stop(self):
        self._jobs.put(None)
