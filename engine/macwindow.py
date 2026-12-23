# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
"""Native macOS window for the packaged (frozen) app only.

main.py calls run() only when the build is a frozen darwin app (see the gate there); the Windows and Linux apps, the
macOS web zip and the source checkout never reach this file and keep their existing browser behaviour. We start the
engine HTTP server on a background thread with SAVEGARAGE_NO_BROWSER=1 (so it never opens a browser) and, on the main
thread, show the UI in a native WKWebView window via pywebview. Milestones are written to the engine log and to
~/Library/Logs/SaveGarage/native-window.log so a headless build check can read them without a screenshot."""
import os, sys, time, threading, urllib.request


def _open_logfile():
    try:
        d = os.path.join(os.path.expanduser('~'), 'Library', 'Logs', 'SaveGarage')
        os.makedirs(d, exist_ok=True)
        return open(os.path.join(d, 'native-window.log'), 'a', encoding='utf-8')
    except Exception:
        return None


_LOG = _open_logfile()


def _say(msg):
    """One milestone line, to stdout (the engine log) and to the native-window log file."""
    line = 'native window: ' + msg
    try:
        print(line, flush=True)
    except Exception:
        pass
    if _LOG is not None:
        try:
            _LOG.write(time.strftime('%Y-%m-%d %H:%M:%S ') + line + '\n')
            _LOG.flush()
        except Exception:
            pass


def _wait_for_server(url, timeout=60):
    """True once the engine answers GET /api/state with 200, or False after timeout seconds."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + 'api/state', timeout=3) as r:
                if getattr(r, 'status', r.getcode()) == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def run(port):
    """Start the engine in the background and show the native window. Returns only when the window is closed.

    Raises before changing anything (so main.py can fall back to the browser) if pywebview is not available."""
    import webview                                 # fail fast, before we touch the environment or start the engine
    os.environ['SAVEGARAGE_NO_BROWSER'] = '1'      # the engine must not open a browser: we show the window ourselves
    import app
    threading.Thread(target=app.main, name='engine', daemon=True).start()
    url = 'http://127.0.0.1:%d/' % port
    if _wait_for_server(url):
        _say('server up')
    else:
        _say('server did not answer /api/state in time; opening the window anyway')
    window = webview.create_window('Save Garage', url, width=1180, height=820, min_size=(900, 640))
    _say('created')

    def _loaded():
        _say('page loaded')
    try:
        window.events.loaded += _loaded
    except Exception:
        pass
    webview.start()                                # blocks on the main thread until the window is closed
    _say('window closed')
    os._exit(0)                                    # take the engine thread and any workers down with the window
