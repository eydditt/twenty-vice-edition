
import os
import socket
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox

import uvicorn

from backend.config import default_sqlite_path
from backend.installed import LocalSetup, create_installed_app
from backend.local_settings import SETTING_NAMES, protect, settings_directory


def listen() -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        listener.bind(("127.0.0.1", 8401))
    except OSError:
        listener.bind(("127.0.0.1", 0))
    listener.listen()
    return listener


def lock_player_data(directory: Path):
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink() or (directory / ".launcher.lock").is_symlink():
        raise OSError("Check the player settings folder.")
    protect(directory)
    file = (directory / ".launcher.lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt

            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        raise RuntimeError("TWENTY is already running. Use the open launcher window.") from None
    return file


def bundle_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def run(window: tk.Tk | None, *, resume: str | None = None):
    os.umask(0o077)
    for name in ("LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING", "LANGSMITH_TRACING", "LANGSMITH_TRACING_V2"):
        os.environ[name] = "false"
    directory = settings_directory()
    if "--remove-data" in sys.argv[1:]:
        remove_player_data(directory)
        return
    with lock_player_data(directory), listen() as listener:
        data = default_sqlite_path().parent
        data.mkdir(parents=True, exist_ok=True, mode=0o700)
        protect(data)
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        setup = LocalSetup(directory, origin)
        root = bundle_root()
        static = root / "ui" if getattr(sys, "frozen", False) else root / "frontend" / ".output" / "public"
        app = create_installed_app(setup, static)
        server = uvicorn.Server(uvicorn.Config(
            app, proxy_headers=False, access_log=False, log_level="warning", log_config=None,
            loop="asyncio", http="h11", ws="none", timeout_graceful_shutdown=25,
        ))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        worker.start()

        def open_browser(settings: bool = False):
            page = f"/setup#setup={setup.token}" if settings or not setup.ready() else f"/login#setup={setup.token}"
            if not webbrowser.open(origin + page):
                messagebox.showinfo("Open TWENTY", f"Open a browser and click the launcher button again.\n{origin}")

        def started():
            if server.started and app.state.session_factory is not None:
                label.set(f"Running at {origin}\nKeep this window open while playing.")
                play.config(state="normal")
                settings_button.config(state="normal")
                if "--smoke-test" not in sys.argv[1:] and "--no-browser" not in sys.argv[1:]:
                    open_browser()
            elif not worker.is_alive() or server.started:
                messagebox.showerror("TWENTY", "The local game could not start. Check the installation and player data permissions.")
                window.destroy()
            else:
                window.after(100, started)

        if window is None:
            try:
                return smoke_test(server, worker, setup, resume)
            finally:
                server.should_exit = True
                worker.join()

        label = tk.StringVar(value="Starting local game…")
        tk.Label(window, textvariable=label, padx=18, pady=14).pack()
        play = tk.Button(window, text="Open game", state="disabled", command=open_browser, width=25)
        play.pack(pady=3)
        settings_button = tk.Button(window, text="Open Settings", state="disabled", command=lambda: open_browser(True), width=25)
        settings_button.pack(pady=3)
        tk.Button(window, text="Close game", command=window.destroy, width=25).pack(pady=10)
        window.after(100, started)
        try:
            window.mainloop()
        finally:
            server.should_exit = True
            worker.join()


def smoke_test(server, worker, setup, resume):
    from http.cookiejar import CookieJar
    import json
    from urllib.error import HTTPError
    from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
    from uuid import uuid4

    origin = setup.origin
    browser = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    headers = {"Origin": origin, "Content-Type": "application/json", "X-Setup-Token": setup.token}

    def request(path, body=None, expected=200):
        data = None if body is None else json.dumps(body).encode()
        try:
            response = browser.open(Request(origin + path, data=data, headers=headers), timeout=5)
        except HTTPError as error:
            response = error
        with response:
            if response.status != expected:
                raise RuntimeError(f"Offline smoke test failed at {path}.")
            token = response.headers.get("X-CSRF-Token")
            if token:
                headers["X-CSRF-Token"] = token
            raw = response.read()
            return json.loads(raw) if raw and response.headers.get_content_type() == "application/json" else raw

    def move(game_id, action, text=None):
        body = {"submission_id": str(uuid4())}
        if text is not None:
            body["text"] = text
        return request(f"/api/games/{game_id}/{action}", body)

    for _ in range(300):
        if server.started or not worker.is_alive():
            break
        time.sleep(.1)
    if not server.started:
        raise RuntimeError("Bundled server failed to start.")
    for path in ("/", "/campaign/progress", "/api/health/db"):
        request(path)
    request("/api/missing", expected=404)
    status = request("/api/setup/status")
    if status["ai_configured"] or status["ready"] != bool(resume):
        raise RuntimeError("Offline smoke test did not start with the expected settings.")
    credentials = {"email": "installer-test@example.com", "password": "Installer smoke test password"}
    if not resume:
        request("/api/setup/save", {"configure_ai": False, "skip_email": True}, 204)
        request("/api/auth/register", {**credentials, "username": "InstallerSmoke"}, 201)
    request("/api/auth/login", credentials)
    request("/api/games", {"mode": "ai"}, 424)
    if resume:
        saved = request(f"/api/games/{resume}")
        if saved["mode"] != "practice" or saved["moves_used"] != 1 or saved["status"] != "playing":
            raise RuntimeError("Offline game did not survive restart.")
        if move(resume, "guess", "Elephant")["status"] != "won":
            raise RuntimeError("Saved practice game could not be finished.")
        smoke_test_model()
        return

    game = request("/api/games", {"mode": "practice"}, 201)
    for _ in range(10):
        answered = move(game["id"], "ask", "Is it an animal?")
        if answered["history"][-1]["text"] != "yes":
            raise RuntimeError("Practice question failed.")
    if not move(game["id"], "hint")["hint_used"] or move(game["id"], "guess", "Elephant")["status"] != "won":
        raise RuntimeError("Practice hint or win failed.")
    game = request("/api/games", {"mode": "practice"}, 201)
    for _ in range(20):
        lost = move(game["id"], "guess", "Pencil")
    if lost["status"] != "lost":
        raise RuntimeError("Practice loss was not recorded.")
    saved = request("/api/games", {"mode": "practice"}, 201)
    move(saved["id"], "ask", "Is it an animal?")
    return saved["id"]


def smoke_test_model():
    import json

    import httpx

    from twenty.llm import test_openai_key

    original = httpx.HTTPTransport.handle_request
    seen = []

    def test_response(_transport, request):
        if str(request.url) != "https://api.openai.com/v1/chat/completions":
            raise RuntimeError("Unexpected model endpoint.")
        body = json.loads(request.content)
        seen.append(body)
        return httpx.Response(200, json={
            "id": "local-smoke", "object": "chat.completion", "created": 1, "model": "gpt-6-luna",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": '{"answer":"yes"}'},
                         "finish_reason": "stop"}],
        })

    httpx.HTTPTransport.handle_request = test_response
    try:
        if not test_openai_key("local-smoke-placeholder", "gpt-6-luna") or len(seen) != 1:
            raise RuntimeError("Bundled model client did not complete the setup test.")
    finally:
        httpx.HTTPTransport.handle_request = original


def remove_player_data(directory: Path):
    if not messagebox.askyesno(
        "TWENTY player data", "Permanently remove local accounts, saves, preferences and settings for this user?",
        default=messagebox.NO,
    ):
        return
    with lock_player_data(directory):
        database = default_sqlite_path()
        for path in (
            directory / "settings.json", directory / "preferences.json", database, *(database.with_name(database.name + suffix)
            for suffix in ("-journal", "-wal", "-shm")),
        ):
            path.unlink(missing_ok=True)


def main():
    if "--smoke-test" in sys.argv[1:]:
        try:
            import httpx
            from twenty import rules

            if (settings_directory() / "settings.json").exists() or default_sqlite_path().exists():
                raise RuntimeError("Use a disposable player profile for installer testing.")
            for name in SETTING_NAMES:
                os.environ.pop(name, None)

            def block_external_http(*args, **kwargs):
                raise AssertionError("Installer smoke tests do not contact external services.")

            httpx.HTTPTransport.handle_request = block_external_http
            httpx.AsyncHTTPTransport.handle_async_request = block_external_http
            rules.pick_secret = lambda: "elephant"
            window = tk.Tk()
            window.withdraw()
            window.destroy()
            game_id = run(None)
            run(None, resume=game_id)
        except Exception:
            raise SystemExit(1) from None
        return
    window = tk.Tk()
    window.title("TWENTY: Vice Edition")
    window.resizable(False, False)
    if "--remove-data" in sys.argv[1:]:
        window.withdraw()
    try:
        run(window)
    except Exception:
        messagebox.showerror("TWENTY", "The local game could not start. Close any other TWENTY launcher and check player data permissions.")
    finally:
        if window.tk.call("info", "commands", "."):
            window.destroy()


if __name__ == "__main__":
    main()
