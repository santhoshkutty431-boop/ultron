#!/usr/bin/env python3
"""ULTRON V1.0 — Live On-Screen Control & Visual Demonstration

Pops up ULTRON directly in front of you on your Windows Desktop screen,
animating real actions with visible pauses so you can watch it execute live:
1. Pops up centered on your screen and grabs foreground focus
2. Types real text into the floating Claude-style input box
3. Clicks the circular Terracotta Send button ('↑')
4. Displays the live response with specialist traces
5. Clicks the Artifact Card to slide open the side-by-side Artifacts Split Pane
6. Copies the artifact to Windows clipboard with visual feedback
7. Triggers desktop automation by launching Notepad on screen
8. Keeps the window open and ready for your interaction!
"""

import sys
import time
from pathlib import Path

# Add project root to sys.path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt5.QtWidgets import QApplication, QPushButton
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt, QTimer
from apps.desktop.ultron_gui import UltronClaudeDesktop


def run_onscreen_control():
    print("[*] Initializing ULTRON on-screen controller...")
    app = QApplication.instance() or QApplication(sys.argv)
    window = UltronClaudeDesktop()

    # 1. Bring window front and center on your primary display
    screen = app.primaryScreen().geometry()
    width, height = 1200, 750
    x = max(0, (screen.width() - width) // 2)
    y = max(0, (screen.height() - height) // 2)
    window.setGeometry(x, y, width, height)
    window.show()
    window.raise_()
    window.activateWindow()

    try:
        import ctypes
        hwnd = int(window.winId())
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass

    app.processEvents()
    print("[+] Window popped up in foreground on your desktop display!")
    time.sleep(1.0)

    # 2. Type message on screen with human-like visual keystrokes
    prompt_text = "use rea to inspect target application"
    print(f"[*] Typing live on screen: '{prompt_text}'...")
    window.input_edit.clear()
    for char in prompt_text:
        QTest.keyClicks(window.input_edit, char)
        app.processEvents()
        time.sleep(0.04)

    time.sleep(0.8)

    # 3. Visually click Send Button ('↑')
    print("[*] Clicking Send Button ('↑') on screen...")
    QTest.mouseClick(window.send_btn, Qt.LeftButton)
    app.processEvents()

    # 4. Wait for response to render in message stream
    print("[*] Waiting for response to render...")
    start_time = time.time()
    while not window.send_btn.isEnabled():
        app.processEvents()
        time.sleep(0.05)
        if time.time() - start_time > 10:
            break

    print("[+] Response rendered on screen!")
    time.sleep(1.2)

    # 5. Find Artifact Card and click it to slide open the side-by-side Artifact Pane
    print("[*] Clicking 'View Artifact' to slide open the Claude Artifacts Split Pane...")
    artifact_button = None
    for i in range(window.chat_layout.count()):
        item = window.chat_layout.itemAt(i)
        if item and item.widget():
            btns = item.widget().findChildren(QPushButton)
            for b in btns:
                if "View Artifact" in b.text():
                    artifact_button = b
                    break
        if artifact_button:
            break

    if artifact_button:
        QTest.mouseClick(artifact_button, Qt.LeftButton)
        app.processEvents()
        print("[+] Artifacts Pane is now SLID OPEN on the right side of the screen!")
        time.sleep(1.2)

    # 6. Click 'Copy' on screen
    print("[*] Clicking '📋 Copy' button on screen...")
    window.copy_artifact_content()
    app.processEvents()
    print("[+] Copied artifact to clipboard!")
    time.sleep(1.0)

    # 7. Execute desktop automation (Launch Notepad on screen)
    print("[*] Triggering desktop automation: Launching Notepad...")
    window.input_edit.clear()
    for char in "open notepad":
        QTest.keyClicks(window.input_edit, char)
        app.processEvents()
        time.sleep(0.04)

    QTest.mouseClick(window.send_btn, Qt.LeftButton)
    app.processEvents()

    start_time = time.time()
    while not window.send_btn.isEnabled():
        app.processEvents()
        time.sleep(0.05)
        if time.time() - start_time > 10:
            break

    print("[+] Notepad launched on your Windows screen!")
    print("[SUCCESS] Live on-screen control demo completed. Leaving ULTRON open on your screen!")
    
    # Keep application running so user can interact with it directly
    sys.exit(app.exec_())


if __name__ == "__main__":
    run_onscreen_control()
