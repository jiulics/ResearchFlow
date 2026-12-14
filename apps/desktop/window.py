"""Windows WebView2 host and packaged application startup check."""

import threading
import time


def open_window(url: str, smoke_test: bool) -> None:
    import webview

    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window(
        "研流 · ResearchFlow",
        url,
        width=1350,
        height=900,
        min_size=(880, 620),
        hidden=smoke_test,
        background_color="#F6F8FC",
    )
    loaded = threading.Event()

    def wait_for(expression: str) -> bool:
        for _ in range(100):
            if window.evaluate_js(expression):
                return True
            time.sleep(0.1)
        return False

    def check_window() -> None:
        try:
            if not window.events.loaded.wait(25):
                return
            if not wait_for("!!document.querySelector('#load-samples:not(:disabled)')"):
                return
            window.evaluate_js("document.querySelector('#load-samples').click()")
            if not wait_for(
                "['0.7030','0.5916'].every(v => Array.from("
                "document.querySelectorAll('[data-source-id]')).some(b=>b.innerText.includes(v)))"
            ):
                return
            window.evaluate_js("document.querySelector('[data-source-id]').click()")
            if wait_for("document.querySelector('#source-line')?.textContent.includes('75')"):
                loaded.set()
        finally:
            window.destroy()

    webview.start(check_window if smoke_test else None, gui="edgechromium", private_mode=True)
    if smoke_test and not loaded.is_set():
        raise RuntimeError("The WebView2 window did not render the workbench.")
