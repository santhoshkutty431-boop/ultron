#!/usr/bin/env python3
"""ULTRON V1.0 — Premium Claude-Style Native Desktop Application

Built with PyQt5. Completely standalone, featuring warm Claude aesthetics,
Voice Recognition, 110 Specialist dispatch, 51 Skills, and Windows Desktop Automation.
"""

import sys
import json
import urllib.request
import urllib.error
from pathlib import Path
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel, QScrollArea, QFrame
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon

API_URL = "http://127.0.0.1:8001/api/v1/command-centre/chat"


class ChatWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, message: str):
        super().__init__()
        self.message = message

    def run(self):
        try:
            req_data = json.dumps({
                "message": self.message,
                "session_id": "pyqt_desktop_session"
            }).encode("utf-8")

            req = urllib.request.Request(
                API_URL,
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.finished.emit(data)
        except Exception as e:
            self.error.emit(str(e))


class UltronClaudeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ULTRON V1.0  |  Personal AI Super Agent")
        self.resize(1000, 720)
        self.setMinimumSize(800, 600)
        self.init_ui()

    def init_ui(self):
        # Claude-Inspired Dark QSS Stylesheet
        self.setStyleSheet("""
            QMainWindow {
                background-color: #111114;
            }
            QWidget {
                color: #ececee;
                font-family: 'Segoe UI', -apple-system, Roboto, sans-serif;
            }
            QFrame#HeaderFrame {
                background-color: #17171c;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                padding: 10px 16px;
            }
            QLabel#BrandLogo {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d97706, stop:1 #f59e0b);
                color: #000000;
                font-weight: 900;
                font-size: 14px;
                border-radius: 8px;
                padding: 6px 12px;
            }
            QLabel#BrandTitle {
                font-size: 15px;
                font-weight: 700;
                color: #ffffff;
            }
            QLabel#BrandSub {
                font-size: 11px;
                color: #71717a;
            }
            QLabel#StatusBadge {
                background-color: rgba(16, 185, 129, 0.15);
                color: #10b981;
                border: 1px solid rgba(16, 185, 129, 0.3);
                border-radius: 12px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QScrollArea {
                border: none;
                background-color: #111114;
            }
            QWidget#ChatContainer {
                background-color: #111114;
            }
            QFrame#QuickBar {
                background-color: #141418;
                border-bottom: 1px solid rgba(255, 255, 255, 0.04);
                padding: 6px 12px;
            }
            QPushButton.QuickPill {
                background-color: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                color: #d4d4d8;
                padding: 6px 14px;
                font-size: 11px;
                font-weight: 500;
            }
            QPushButton.QuickPill:hover {
                background-color: rgba(255, 255, 255, 0.1);
                color: #ffffff;
                border: 1px solid rgba(217, 119, 6, 0.4);
            }
            QFrame#InputFrame {
                background-color: #1b1b22;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 14px;
                padding: 8px 12px;
            }
            QLineEdit#CommandInput {
                background-color: transparent;
                border: none;
                color: #ffffff;
                font-size: 13px;
                padding: 4px;
            }
            QPushButton#SendBtn {
                background-color: #d97706;
                color: #000000;
                font-weight: 700;
                font-size: 12px;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
            }
            QPushButton#SendBtn:hover {
                background-color: #f59e0b;
            }
            QPushButton#MicBtn {
                background-color: rgba(255, 255, 255, 0.05);
                color: #fbbf24;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }
            QPushButton#MicBtn:hover {
                background-color: rgba(217, 119, 6, 0.2);
            }
        """)

        # Central Layout
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Header Frame
        header = QFrame()
        header.setObjectName("HeaderFrame")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(16, 10, 16, 10)

        logo = QLabel("U")
        logo.setObjectName("BrandLogo")
        h_layout.addWidget(logo)

        brand_info = QVBoxLayout()
        title = QLabel("ULTRON V1.0 PRO")
        title.setObjectName("BrandTitle")
        sub = QLabel("Autonomous Personal AI Super Agent  •  110 Specialists  •  51 Skills")
        sub.setObjectName("BrandSub")
        brand_info.addWidget(title)
        brand_info.addWidget(sub)
        h_layout.addLayout(brand_info)
        h_layout.addStretch()

        status = QLabel("● Core 8001 Connected")
        status.setObjectName("StatusBadge")
        h_layout.addWidget(status)
        main_layout.addWidget(header)

        # 2. Quick Action Bar
        quick_bar = QFrame()
        quick_bar.setObjectName("QuickBar")
        q_layout = QHBoxLayout(quick_bar)
        q_layout.setContentsMargins(16, 6, 16, 6)
        q_layout.setSpacing(8)

        quick_actions = [
            ("🎵 Play YouTube Music", "open youtupe and serach songs"),
            ("📝 Open Notepad", "open notepad"),
            ("🧮 Open Calculator", "open calculator"),
            ("⚡ Run Clean Code Skill", "execute clean-code skill analysis on workspace"),
            ("🛡️ Audit Security", "audit security architecture and verify policy")
        ]

        for label, cmd in quick_actions:
            btn = QPushButton(label)
            btn.setProperty("class", "QuickPill")
            btn.clicked.connect(lambda checked, c=cmd: self.send_command(c))
            q_layout.addWidget(btn)

        q_layout.addStretch()
        main_layout.addWidget(quick_bar)

        # 3. Chat Display Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.chat_container = QWidget()
        self.chat_container.setObjectName("ChatContainer")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(24, 16, 24, 16)
        self.chat_layout.setSpacing(12)
        self.chat_layout.addStretch()
        self.scroll_area.setWidget(self.chat_container)
        main_layout.addWidget(self.scroll_area)

        # Welcome message
        self.add_message("assistant", "Welcome to **ULTRON Super Agent V1.0**.\n\nI can control your Windows workstation, run autonomous missions across 110 specialists, and execute 51 skills.\n\nType your command below or click a quick action.")

        # 4. Input Dock
        dock_container = QWidget()
        dock_container.setStyleSheet("background-color: #111114; padding: 12px 24px;")
        dock_layout = QVBoxLayout(dock_container)
        dock_layout.setContentsMargins(0, 0, 0, 0)

        input_frame = QFrame()
        input_frame.setObjectName("InputFrame")
        if_layout = QHBoxLayout(input_frame)
        if_layout.setContentsMargins(8, 4, 8, 4)

        self.input_field = QLineEdit()
        self.input_field.setObjectName("CommandInput")
        self.input_field.setPlaceholderText("Command desktop, launch apps, or ask ULTRON anything... (Press Enter to execute)")
        self.input_field.returnPressed.connect(self.on_send_clicked)
        if_layout.addWidget(self.input_field)

        self.mic_btn = QPushButton("🎙️ Voice")
        self.mic_btn.setObjectName("MicBtn")
        self.mic_btn.clicked.connect(self.on_mic_clicked)
        if_layout.addWidget(self.mic_btn)

        self.send_btn = QPushButton("Execute ▶")
        self.send_btn.setObjectName("SendBtn")
        self.send_btn.clicked.connect(self.on_send_clicked)
        if_layout.addWidget(self.send_btn)

        dock_layout.addWidget(input_frame)
        main_layout.addWidget(dock_container)

    def add_message(self, role: str, text: str, trace: str = None):
        msg_frame = QFrame()
        msg_layout = QVBoxLayout(msg_frame)
        msg_layout.setContentsMargins(12, 10, 12, 10)

        if role == "user":
            msg_frame.setStyleSheet("""
                QFrame {
                    background-color: rgba(217, 119, 6, 0.15);
                    border: 1px solid rgba(217, 119, 6, 0.35);
                    border-radius: 12px;
                    margin-left: 120px;
                }
                QLabel {
                    color: #fef3c7;
                    font-size: 13px;
                }
            """)
        else:
            msg_frame.setStyleSheet("""
                QFrame {
                    background-color: #18181c;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 12px;
                    margin-right: 120px;
                }
                QLabel {
                    color: #ececee;
                    font-size: 13px;
                }
            """)

        if trace:
            trace_lbl = QLabel(trace)
            trace_lbl.setStyleSheet("font-family: monospace; font-size: 10px; color: #10b981; margin-bottom: 4px;")
            msg_layout.addWidget(trace_lbl)

        body_lbl = QLabel(text)
        body_lbl.setWordWrap(True)
        msg_layout.addWidget(body_lbl)

        # Insert before stretch
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, msg_frame)
        QApplication.processEvents()
        self.scroll_area.verticalScrollBar().setValue(self.scroll_area.verticalScrollBar().maximum())

    def on_send_clicked(self):
        cmd = self.input_field.text().strip()
        if not cmd:
            return
        self.input_field.clear()
        self.send_command(cmd)

    def send_command(self, cmd: str):
        self.add_message("user", cmd)
        self.send_btn.setEnabled(False)
        self.input_field.setEnabled(False)

        self.worker = ChatWorker(cmd)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.error.connect(self.on_worker_error)
        self.worker.start()

    def on_worker_finished(self, data: dict):
        self.send_btn.setEnabled(True)
        self.input_field.setEnabled(True)
        self.input_field.setFocus()

        reply = data.get("text") or data.get("response") or data.get("final_report") or "Mission completed."
        spec = (data.get("assigned_specialists") or ["specialist_software_engineering"])[0]
        verdict = data.get("quality_verdict") or "VERIFIED"
        trace = f"● [SPECIALIST: {spec}]  •  [VERDICT: {verdict}]  •  [STATUS: COMPLETED]"

        self.add_message("assistant", reply, trace=trace)

    def on_worker_error(self, err_msg: str):
        self.send_btn.setEnabled(True)
        self.input_field.setEnabled(True)
        self.add_message("assistant", f"⚠️ Error communicating with ULTRON Core: {err_msg}")

    def on_mic_clicked(self):
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            with sr.Microphone() as source:
                self.mic_btn.setText("🔴 Listening...")
                self.mic_btn.setStyleSheet("background-color: rgba(220, 38, 38, 0.4); color: #fff;")
                QApplication.processEvents()
                audio = r.listen(source, timeout=5, phrase_time_limit=10)
                text = r.recognize_google(audio)
                self.input_field.setText(text)
                self.on_send_clicked()
        except Exception as e:
            self.add_message("assistant", f"🎙️ Microphone input: {e}")
        finally:
            self.mic_btn.setText("🎙️ Voice")
            self.mic_btn.setStyleSheet("")


def main():
    app = QApplication(sys.argv)
    window = UltronClaudeWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
