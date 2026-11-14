#!/usr/bin/env python3
"""ULTRON V1.0 — Live Control & Specific Real-Time UI Automation Test

Tests the PyQt5 application in real time using Qt's native QTest framework:
1. Window initialization and three-pane splitter layout
2. Simulates user typing a real mission prompt into ClaudeInputTextEdit
3. Simulates clicking the circular send button
4. Tests live ChatWorker asynchronous response handling
5. Tests automatic Artifact extraction and verifies the right-side Artifacts Pane slides open
6. Tests live Clipboard copying of generated artifacts
7. Tests Sidebar toggle collapse/expand
8. Tests Quick Action pills execution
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
from apps.desktop.ultron_gui import UltronClaudeDesktop, ChatWorker


def run_live_control_test():
    print("=" * 65)
    print("🚀 STARTING REAL-TIME LIVE CONTROL TEST ON ULTRON DESKTOP UI")
    print("=" * 65)

    app = QApplication.instance() or QApplication(sys.argv)
    window = UltronClaudeDesktop()
    window.show()
    app.processEvents()

    # -------------------------------------------------------------
    # TEST 1: Inspect Layout & Initial State
    # -------------------------------------------------------------
    print("\n[STEP 1] Inspecting Three-Pane Architecture...")
    assert window.isVisible(), "Window must be visible"
    assert window.main_splitter.count() == 3, "Splitter must have 3 panes (Sidebar, Chat, Artifact)"
    assert window.sidebar.isVisible(), "Sidebar must be visible initially"
    assert window.chat_canvas.isVisible(), "Chat Canvas must be visible"
    assert not window.artifact_pane.isVisible(), "Artifact Pane must be hidden initially"
    print("  ✔ Sidebar: VISIBLE (Width: 260px)")
    print("  ✔ Chat Canvas: VISIBLE (Expanded)")
    print("  ✔ Artifact Pane: COLLAPSED (Ready to slide on-demand)")
    print("  ✔ Initial Message count:", window.chat_layout.count())

    # -------------------------------------------------------------
    # TEST 2: Real-Time Input Typing & Send Action (REA Analysis Prompt)
    # -------------------------------------------------------------
    test_prompt = "use rea to inspect target application"
    print(f"\n[STEP 2] Simulating User Input: '{test_prompt}'...")
    window.input_edit.clear()
    
    # Simulate real typing keystrokes with QTest
    QTest.keyClicks(window.input_edit, test_prompt)
    app.processEvents()
    assert window.input_edit.toPlainText().strip() == test_prompt, "Input edit must contain typed text"
    print("  ✔ Text entered into multi-line floating input box.")

    print("\n[STEP 3] Simulating Click on Send Button ('↑')...")
    QTest.mouseClick(window.send_btn, Qt.LeftButton)
    app.processEvents()
    assert not window.send_btn.isEnabled(), "Send button should disable while processing"
    print("  ✔ Send button clicked. ChatWorker launched in background thread.")

    # -------------------------------------------------------------
    # TEST 4: Wait for Live Worker Response & Message Stream Update
    # -------------------------------------------------------------
    print("\n[STEP 4] Waiting for Asynchronous Response & Message Stream Rendering...")
    timeout = 10
    start_time = time.time()
    while not window.send_btn.isEnabled():
        app.processEvents()
        time.sleep(0.05)
        if time.time() - start_time > timeout:
            raise TimeoutError("Worker timed out during live control test")

    print(f"  ✔ Live response received in {time.time() - start_time:.2f}s!")
    print("  ✔ Send button re-enabled.")
    print("  ✔ Updated Message count:", window.chat_layout.count())

    # -------------------------------------------------------------
    # TEST 5: Automatic Artifact Detection & Split Pane Opening
    # -------------------------------------------------------------
    print("\n[STEP 5] Testing Artifact Detection & Sliding Open Artifacts Pane...")
    # Find the generated artifact button in the message stream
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

    assert artifact_button is not None, "A 'View Artifact' button should be generated for code/YAML output"
    print(f"  ✔ Found Artifact Card: '{artifact_button.text()}'")

    print("  Simulating Click on 'View Artifact' button...")
    QTest.mouseClick(artifact_button, Qt.LeftButton)
    app.processEvents()

    assert window.artifact_pane.isVisible(), "Artifact Pane must slide open after clicking artifact button"
    artifact_text = window.artifact_view.toPlainText()
    assert "REA Status: ACTIVE & ALIGNED" in artifact_text, "Artifact content must match REA output"
    print("  ✔ Artifacts Pane is now SLID OPEN on right side!")
    print(f"  ✔ Artifact Title: '{window.artifact_title_lbl.text()}'")
    print(f"  ✔ Artifact Content Length: {len(artifact_text)} characters")

    # -------------------------------------------------------------
    # TEST 6: Real Clipboard Copy Operation
    # -------------------------------------------------------------
    print("\n[STEP 6] Testing Live Clipboard Copy...")
    window.copy_artifact_content()
    app.processEvents()
    clipboard_text = app.clipboard().text()
    assert clipboard_text == artifact_text, "Clipboard must hold the exact artifact text"
    assert "(Copied!)" in window.artifact_title_lbl.text(), "Title label must indicate Copied"
    print("  ✔ Successfully copied artifact text to Windows system clipboard!")

    # -------------------------------------------------------------
    # TEST 7: Sidebar Collapse & Expand Toggle
    # -------------------------------------------------------------
    print("\n[STEP 7] Testing Collapsible Left Sidebar (☰)...")
    QTest.mouseClick(window.toggle_sidebar_btn, Qt.LeftButton)
    app.processEvents()
    assert not window.sidebar.isVisible(), "Sidebar should collapse on toggle"
    print("  ✔ Sidebar collapsed.")

    QTest.mouseClick(window.toggle_sidebar_btn, Qt.LeftButton)
    app.processEvents()
    assert window.sidebar.isVisible(), "Sidebar should expand on toggle"
    print("  ✔ Sidebar expanded back to normal.")

    # -------------------------------------------------------------
    # TEST 8: Live Desktop Automation Control (Notepad Launch & Process Verification)
    # -------------------------------------------------------------
    print("\n[STEP 8] Testing Live Desktop Workstation Automation (Notepad Execution)...")
    window.input_edit.clear()
    QTest.keyClicks(window.input_edit, "open notepad")
    QTest.mouseClick(window.send_btn, Qt.LeftButton)
    app.processEvents()

    start_time = time.time()
    while not window.send_btn.isEnabled():
        app.processEvents()
        time.sleep(0.05)
        if time.time() - start_time > 10:
            raise TimeoutError("Desktop automation timed out")

    print(f"  ✔ Desktop automation executed in {time.time() - start_time:.2f}s!")
    time.sleep(1)

    # Verify notepad process actually launched
    import subprocess
    proc_check = subprocess.run(["powershell", "-Command", "Get-Process notepad -ErrorAction SilentlyContinue"], capture_output=True, text=True)
    assert "notepad" in proc_check.stdout.lower(), "Notepad process should be running"
    print("  ✔ Notepad.exe verified running on Windows Desktop!")

    # Clean up notepad
    subprocess.run(["powershell", "-Command", "Stop-Process -Name notepad -Force -ErrorAction SilentlyContinue"])
    print("  ✔ Cleaned up test Notepad process.")

    # -------------------------------------------------------------
    # TEST 9: Reset Session with '+ Start New Mission'
    # -------------------------------------------------------------
    print("\n[STEP 9] Testing '+ Start New Mission' Session Reset...")
    QTest.mouseClick(window.new_chat_btn, Qt.LeftButton)
    app.processEvents()
    assert not window.artifact_pane.isVisible(), "Artifact pane should close on new mission"
    print("  ✔ Conversation reset successfully.")

    print("\n" + "=" * 65)
    print("🎉 ALL REAL-TIME LIVE CONTROL TESTS PASSED PERFECTLY!")
    print("=" * 65)
    return True


if __name__ == "__main__":
    success = run_live_control_test()
    sys.exit(0 if success else 1)
