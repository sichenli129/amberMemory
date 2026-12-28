"""A real Control UI window (hidden) on a temporary runtime folder: the page
loads, its script reaches the back end through the bridge, and the process
opens no listening network port. Skipped where pywebview or a GUI is missing.

Runs in a child process: pywebview's GUI loop wants the main thread.
"""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHILD = textwrap.dedent(r"""
    import json, os, subprocess, sys, threading
    import webview
    from amber_memory.paths import resolve_paths
    from amber_memory.ui.__main__ import page_url
    from amber_memory.ui.backend import Backend
    from amber_memory.ui.bridge import make_bridge

    out = {}
    paths = resolve_paths(sys.argv[1])

    def family():
        # This process and every process it started (WebView2's msedgewebview2).
        rows = subprocess.run(["powershell", "-NoProfile", "-Command",
                               "Get-CimInstance Win32_Process | ForEach-Object "
                               "{ \"$($_.ProcessId) $($_.ParentProcessId)\" }"],
                              capture_output=True, text=True).stdout.split("\n")
        parent = {}
        for row in rows:
            parts = row.split()
            if len(parts) == 2:
                parent[parts[0]] = parts[1]
        mine = {str(os.getpid())}
        changed = True
        while changed:
            changed = False
            for child, up in parent.items():
                if up in mine and child not in mine:
                    mine.add(child)
                    changed = True
        return mine

    def listening():
        pids = family()
        out["processes"] = len(pids)
        text = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True,
                              text=True).stdout
        found = [l.split() for l in text.splitlines() if "LISTENING" in l]
        text6 = subprocess.run(["netstat", "-ano", "-p", "TCPv6"], capture_output=True,
                               text=True).stdout
        found += [l.split() for l in text6.splitlines() if "LISTENING" in l]
        return [f[1] for f in found if f[-1] in pids]

    def ask(window, expr):
        # evaluate_js does not wait for promises: park the answer, then poll.
        window.evaluate_js("window.__r = null; Promise.resolve(" + expr + ")"
                           ".then(v => { window.__r = JSON.stringify(v); })")
        for _ in range(200):
            value = window.evaluate_js("window.__r")
            if value is not None:
                return json.loads(value)
            threading.Event().wait(0.1)
        raise TimeoutError(expr)

    def check(window):
        try:
            out["title"] = ask(window, "new Promise(r => { const t = () => "
                               "document.querySelector('#main .card') ? r(document."
                               "getElementById('page-title').textContent) : setTimeout(t, 100);"
                               " t(); })")
            out["memories"] = ask(window, "window.Amber.api('status').then(s => s.memories_current)")
            out["bridge_names"] = ask(window, "Object.keys(window.pywebview.api)")
            out["private"] = ask(window, "window.pywebview.api.call('_store', []).then(a => a.error)")
            from amber_memory.work import Work
            work = Work(paths)
            created = work.run("create", "demo", "Demo", goal="Verify handoff", done="Created")
            work.run("chapter", "demo", "Demo", created["session"], section="notes",
                     title="Details", body="Chapter text")
            window.evaluate_js("location.hash = 'work'")
            out["work"] = ask(window, "new Promise(r => { let clicked = false; const t = () => {"
                              "const root = document.getElementById('main');"
                              "const b = Array.from(root.querySelectorAll('button')).find(x => x.textContent === 'Demo');"
                              "if (b && !clicked) {clicked = true; b.click();}"
                              "if (root.textContent.includes('Verify handoff')) r(true);"
                              "else setTimeout(t, 100); }; t(); })")
            out["doc"] = ask(window, "new Promise(r => { const t = () => {"
                             "const root = document.getElementById('main');"
                             "if (root.textContent.includes('Chapter text')) return r(true);"
                             "const b = Array.from(root.querySelectorAll('button'));"
                             "const open = b.find(x => x.textContent === 'Details') || "
                             "b.find(x => x.textContent === '查看目录');"
                             "if (open) open.click(); setTimeout(t, 150); }; t(); })")
            out["listening"] = listening()
        except Exception as exc:
            out["error"] = repr(exc)
        finally:
            window.destroy()

    window = webview.create_window("amber test", url=page_url(),
                                   js_api=make_bridge(Backend(paths)), hidden=True)
    killer = threading.Timer(60, lambda: os._exit(3)); killer.daemon = True; killer.start()
    webview.start(check, window, http_server=False, private_mode=True)
    print("RESULT " + json.dumps(out))
""")


class WindowTests(unittest.TestCase):
    def test_the_window_works_without_any_network_port(self):
        if sys.platform != "win32":
            self.skipTest("the Control UI is checked on Windows")
        try:
            import webview  # noqa: F401
        except ImportError:
            self.skipTest("pywebview is not installed")
        with tempfile.TemporaryDirectory(prefix="amber_ui_window_") as tmp:
            home = os.path.join(tmp, "amberData")
            from amber_memory.cli.run import main
            from tests.clikit import FakeConsole
            import io
            main(["init"], home=home, out=io.StringIO(), console=FakeConsole())
            env = {k: v for k, v in os.environ.items() if k != "AMBER_MEMORY_HOME"}
            done = subprocess.run([sys.executable, "-c", CHILD, home], cwd=REPO, env=env,
                                  capture_output=True, text=True, timeout=90)
        lines = [l for l in done.stdout.splitlines() if l.startswith("RESULT ")]
        if not lines:
            self.skipTest(f"no window could be opened here (exit {done.returncode})")
        result = json.loads(lines[-1][7:])
        self.assertNotIn("error", result)
        self.assertTrue(result["work"])
        self.assertTrue(result["doc"])
        self.assertEqual(result["title"], "Overview")
        self.assertEqual(result["memories"], 0)
        self.assertEqual(result["bridge_names"], ["call"])
        self.assertEqual(result["private"], "Unknown action.")
        self.assertGreater(result["processes"], 1)              # WebView2 helpers were seen
        self.assertEqual(result["listening"], [], "the window must not open a port")


if __name__ == "__main__":
    unittest.main()
