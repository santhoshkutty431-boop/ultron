#!/usr/bin/env python3
"""ULTRON V1.0 — Autonomous Personal AI Super Agent

Styled with Claude Anthropic's premium warm dark aesthetic, featuring:
- ULTRON Creative Identity & Super Agent Core (110 Specialists, 51 Skills, Creator Brain)
- Claude-Inspired Three-Pane Interface: Collapsible Navigation Sidebar, Chat Canvas, Side-by-Side Artifacts Pane
- Claude-Style Centered Floating Input Card with Multi-Line Expansion, Voice Input, and File Attachments
- Native REA (Reverse Engineer Anything) Engine Integration
- Windows Workstation Control (Desktop Automation, YouTube Music, Notepad, Calculator, Security Audit)
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QEvent, QPoint, QSize, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QFont, QIcon, QKeySequence, QPalette, QTextCursor
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

API_URL = "http://127.0.0.1:8001/api/v1/command-centre/chat"

# Claude Anthropic Warm Theme Colors with ULTRON Amber Highlights
CLAUDE_BG = "#1F1E1B"            # Warm dark canvas
CLAUDE_SIDEBAR_BG = "#171715"    # Darker sidebar canvas
CLAUDE_CARD_BG = "#262522"       # Raised card surface
CLAUDE_INPUT_BG = "#292825"      # Floating input background
CLAUDE_HOVER = "#32312D"         # Hover state
CLAUDE_BORDER = "rgba(255, 255, 255, 0.08)"
ULTRON_ACCENT = "#D97706"        # ULTRON signature Warm Amber / Terracotta
ULTRON_ACCENT_HOVER = "#F59E0B"
ULTRON_ACCENT_ACTIVE = "#B45309"
CLAUDE_TEXT_PRIMARY = "#ECECEE"
CLAUDE_TEXT_MUTED = "#9E9E96"
CLAUDE_CODE_BG = "#161513"


class ChatWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, message: str, session_id: str = "ultron_desktop_session"):
        super().__init__()
        self.message = message
        self.session_id = session_id

    def run(self):
        # 1. Attempt connection with live ULTRON backend server (Port 8001)
        try:
            req_data = json.dumps({
                "message": self.message,
                "session_id": self.session_id
            }).encode("utf-8")

            req = urllib.request.Request(
                API_URL,
                data=req_data,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "ULTRON-Desktop-Pro/1.0"
                }
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.finished.emit(data)
                return
        except Exception:
            pass

        # 2. Resilient Autonomous Agent Engine (LLM + Dynamic Tool Calling + Universal Dispatch)
        try:
            from backend.app.modules.agent_runtime.engine.autonomous_agent import global_autonomous_agent
            agent_res = global_autonomous_agent.execute(self.message)
            self.finished.emit({
                "response": agent_res.get("response", "Autonomous agent completed execution."),
                "assigned_specialists": ["specialist_autonomous_agent"],
                "quality_verdict": "VERIFIED" if agent_res.get("success") else "FAILED",
                "thought": agent_res.get("thought"),
                "tools_executed": agent_res.get("tools_called", []),
                "evidence": agent_res.get("evidence", []),
            })
            return
        except Exception as exc:
            self.error.emit(f"Autonomous agent runtime encountered error: {exc}")


class ClaudeInputTextEdit(QTextEdit):
    """Multi-line auto-expanding input box matching Claude Desktop behavior."""
    returnPressed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Command ULTRON, launch desktop tools, or run reverse-engineering missions...")
        self.setMaximumHeight(160)
        self.setMinimumHeight(44)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                color: {CLAUDE_TEXT_PRIMARY};
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', sans-serif;
                font-size: 14px;
                line-height: 1.5;
                padding: 4px;
            }}
        """)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Return and not (event.modifiers() & Qt.ShiftModifier):
            event.accept()
            self.returnPressed.emit()
        else:
            super().keyPressEvent(event)


class UltronClaudeDesktop(QMainWindow):
    """ULTRON Super Agent Desktop Application styled with Claude's premium aesthetic."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ULTRON V1.0  |  Personal AI Super Agent")
        self.resize(1280, 800)
        self.setMinimumSize(960, 640)

        self.active_artifact_content = ""
        self.active_artifact_title = ""
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {CLAUDE_BG};
            }}
            QWidget {{
                color: {CLAUDE_TEXT_PRIMARY};
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', sans-serif;
            }}
            QSplitter::handle {{
                background-color: {CLAUDE_BORDER};
                width: 1px;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 8px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(255, 255, 255, 0.15);
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(255, 255, 255, 0.25);
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

        # Main horizontal splitter (Sidebar | Chat Canvas | Artifact Pane)
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(self.main_splitter)

        # 1. Left Sidebar
        self.sidebar = self.build_sidebar()
        self.main_splitter.addWidget(self.sidebar)

        # 2. Center Chat Canvas
        self.chat_canvas = self.build_chat_canvas()
        self.main_splitter.addWidget(self.chat_canvas)

        # 3. Right Artifact Pane (Side-by-Side Claude Split View)
        self.artifact_pane = self.build_artifact_pane()
        self.main_splitter.addWidget(self.artifact_pane)
        self.artifact_pane.hide()

        # Proportions: Sidebar 260px, Chat flexible, Artifacts 420px
        self.main_splitter.setSizes([260, 760, 0])
        self.main_splitter.setCollapsible(0, True)
        self.main_splitter.setCollapsible(1, False)
        self.main_splitter.setCollapsible(2, True)

    def build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setMinimumWidth(200)
        sidebar.setMaximumWidth(320)
        sidebar.setStyleSheet(f"""
            QWidget#Sidebar {{
                background-color: {CLAUDE_SIDEBAR_BG};
                border-right: 1px solid {CLAUDE_BORDER};
            }}
        """)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(12)

        # Header with ULTRON Brand Logo and title
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        logo_lbl = QLabel("U")
        logo_lbl.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d97706, stop:1 #f59e0b);
            color: #000000;
            font-size: 15px;
            font-weight: 900;
            border-radius: 8px;
            padding: 4px 10px;
        """)
        header_layout.addWidget(logo_lbl)

        brand_info = QVBoxLayout()
        brand_info.setSpacing(1)
        brand_lbl = QLabel("ULTRON")
        brand_lbl.setStyleSheet(f"""
            font-size: 16px;
            font-weight: 800;
            color: #ffffff;
            letter-spacing: 0.5px;
        """)
        sub_lbl = QLabel("Super Agent • 110 Specialists")
        sub_lbl.setStyleSheet(f"font-size: 10px; color: {CLAUDE_TEXT_MUTED};")
        brand_info.addWidget(brand_lbl)
        brand_info.addWidget(sub_lbl)
        header_layout.addLayout(brand_info)

        badge_lbl = QLabel("PRO")
        badge_lbl.setStyleSheet(f"""
            background-color: rgba(217, 119, 6, 0.2);
            color: {ULTRON_ACCENT};
            border: 1px solid rgba(217, 119, 6, 0.4);
            border-radius: 8px;
            font-size: 10px;
            font-weight: 700;
            padding: 2px 6px;
        """)
        header_layout.addWidget(badge_lbl)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        # "+ Start new mission" Action Button
        self.new_chat_btn = QPushButton("＋  Start new mission")
        self.new_chat_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.new_chat_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CLAUDE_CARD_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 10px;
                color: {CLAUDE_TEXT_PRIMARY};
                font-size: 13px;
                font-weight: 600;
                padding: 10px 14px;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {CLAUDE_HOVER};
                border-color: rgba(217, 119, 6, 0.35);
            }}
        """)
        self.new_chat_btn.clicked.connect(self.on_new_mission_clicked)
        layout.addWidget(self.new_chat_btn)

        # Section Label: Recent Missions
        recents_label = QLabel("Recent Missions")
        recents_label.setStyleSheet(f"""
            color: {CLAUDE_TEXT_MUTED};
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-top: 8px;
        """)
        layout.addWidget(recents_label)

        # Recent missions list
        self.recents_list = QListWidget()
        self.recents_list.setStyleSheet(f"""
            QListWidget {{
                background: transparent;
                border: none;
                outline: none;
            }}
            QListWidget::item {{
                color: {CLAUDE_TEXT_PRIMARY};
                padding: 8px 10px;
                border-radius: 8px;
                font-size: 13px;
                margin-bottom: 2px;
            }}
            QListWidget::item:hover {{
                background-color: {CLAUDE_HOVER};
            }}
            QListWidget::item:selected {{
                background-color: rgba(217, 119, 6, 0.2);
                color: #ffffff;
                font-weight: 600;
            }}
        """)
        self.recents_list.addItem("Current Mission Session")
        self.recents_list.addItem("REA Reverse Engineering Hub")
        self.recents_list.addItem("Creator OS Story Universe")
        self.recents_list.addItem("Desktop Automation Engine")
        self.recents_list.addItem("Security & Governance Audit")
        layout.addWidget(self.recents_list)

        # Workspaces / Projects Section
        workspaces_label = QLabel("Active Workspaces")
        workspaces_label.setStyleSheet(f"""
            color: {CLAUDE_TEXT_MUTED};
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-top: 10px;
        """)
        layout.addWidget(workspaces_label)

        self.workspaces_list = QListWidget()
        self.workspaces_list.setFixedHeight(70)
        self.workspaces_list.setStyleSheet(f"""
            QListWidget {{
                background: transparent;
                border: none;
                outline: none;
            }}
            QListWidget::item {{
                color: {CLAUDE_TEXT_MUTED};
                font-size: 12px;
                padding: 4px 8px;
                border-radius: 6px;
            }}
            QListWidget::item:hover {{
                color: #ffffff;
                background-color: {CLAUDE_HOVER};
            }}
        """)
        self.workspaces_list.addItem("📁 creator v1 (Monorepo)")
        self.workspaces_list.addItem("📁 ZenitsuLiveBot")
        layout.addWidget(self.workspaces_list)

        layout.addStretch()

        # User Profile Tile at Bottom
        profile_frame = QFrame()
        profile_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {CLAUDE_CARD_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 10px;
                padding: 8px;
            }}
        """)
        p_layout = QHBoxLayout(profile_frame)
        p_layout.setContentsMargins(6, 6, 6, 6)
        p_layout.setSpacing(10)

        avatar = QLabel("U")
        avatar.setStyleSheet(f"""
            background-color: {ULTRON_ACCENT};
            color: #000000;
            font-weight: 900;
            font-size: 13px;
            border-radius: 14px;
            min-width: 28px;
            max-width: 28px;
            min-height: 28px;
            max-height: 28px;
            qproperty-alignment: AlignCenter;
        """)
        p_layout.addWidget(avatar)

        user_info = QVBoxLayout()
        user_info.setSpacing(1)
        user_name = QLabel("ULTRON Owner")
        user_name.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {CLAUDE_TEXT_PRIMARY};")
        user_plan = QLabel("● Core 8001 Ready • 51 Skills")
        user_plan.setStyleSheet("font-size: 10px; color: #10b981; font-weight: 500;")
        user_info.addWidget(user_name)
        user_info.addWidget(user_plan)
        p_layout.addLayout(user_info)
        p_layout.addStretch()

        layout.addWidget(profile_frame)
        return sidebar

    def build_chat_canvas(self) -> QWidget:
        canvas = QWidget()
        canvas.setObjectName("ChatCanvas")
        canvas.setStyleSheet(f"background-color: {CLAUDE_BG};")

        layout = QVBoxLayout(canvas)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Top Navigation Bar
        top_bar = QFrame()
        top_bar.setStyleSheet(f"""
            QFrame {{
                background-color: {CLAUDE_BG};
                border-bottom: 1px solid {CLAUDE_BORDER};
                padding: 8px 16px;
            }}
        """)
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(16, 6, 16, 6)
        tb_layout.setSpacing(12)

        # Sidebar Toggle Button
        self.toggle_sidebar_btn = QPushButton("☰")
        self.toggle_sidebar_btn.setFixedSize(32, 32)
        self.toggle_sidebar_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.toggle_sidebar_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 6px;
                color: {CLAUDE_TEXT_MUTED};
                font-size: 14px;
            }}
            QPushButton:hover {{
                background: {CLAUDE_HOVER};
                color: {CLAUDE_TEXT_PRIMARY};
            }}
        """)
        self.toggle_sidebar_btn.clicked.connect(self.toggle_sidebar)
        tb_layout.addWidget(self.toggle_sidebar_btn)

        # Current Mission Title
        self.chat_title = QLabel("Command Center: Creative Super Agent")
        self.chat_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {CLAUDE_TEXT_PRIMARY};")
        tb_layout.addWidget(self.chat_title)

        tb_layout.addStretch()

        # Model Selector Pill (ULTRON 3.8 / 110 Specialists)
        self.model_pill = QPushButton("⚡  ULTRON 3.8 Super Agent  ▾")
        self.model_pill.setCursor(QCursor(Qt.PointingHandCursor))
        self.model_pill.setStyleSheet(f"""
            QPushButton {{
                background-color: {CLAUDE_CARD_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 8px;
                color: {CLAUDE_TEXT_PRIMARY};
                font-size: 12px;
                font-weight: 600;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {CLAUDE_HOVER};
                border-color: rgba(217, 119, 6, 0.4);
            }}
        """)
        tb_layout.addWidget(self.model_pill)

        # Artifacts Panel Toggle Button
        self.toggle_artifact_btn = QPushButton("⊞  Artifacts Pane")
        self.toggle_artifact_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.toggle_artifact_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 8px;
                color: {CLAUDE_TEXT_MUTED};
                font-size: 12px;
                font-weight: 500;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {CLAUDE_HOVER};
                color: {CLAUDE_TEXT_PRIMARY};
            }}
        """)
        self.toggle_artifact_btn.clicked.connect(self.toggle_artifact_pane)
        tb_layout.addWidget(self.toggle_artifact_btn)

        layout.addWidget(top_bar)

        # 2. Quick Action Pills (ULTRON Creative & Desktop Actions)
        quick_frame = QFrame()
        quick_frame.setStyleSheet(f"background-color: {CLAUDE_BG}; padding: 6px 20px;")
        q_layout = QHBoxLayout(quick_frame)
        q_layout.setContentsMargins(16, 4, 16, 4)
        q_layout.setSpacing(8)

        pills = [
            ("🎵 Play YouTube Music", "open youtupe and serach songs"),
            ("📝 Open Notepad", "open notepad"),
            ("🧮 Calculator", "open calculator"),
            ("🔍 REA Reverse Engineering", "use rea to inspect target application"),
            ("⚡ Clean Code Analysis", "execute clean-code skill analysis on workspace"),
            ("🛡️ Audit Security", "audit security architecture and verify policy")
        ]
        for label, cmd in pills:
            btn = QPushButton(label)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {CLAUDE_CARD_BG};
                    border: 1px solid {CLAUDE_BORDER};
                    border-radius: 12px;
                    color: {CLAUDE_TEXT_MUTED};
                    font-size: 11px;
                    font-weight: 500;
                    padding: 5px 12px;
                }}
                QPushButton:hover {{
                    background-color: {CLAUDE_HOVER};
                    color: #ffffff;
                    border-color: rgba(217, 119, 6, 0.4);
                }}
            """)
            btn.clicked.connect(lambda checked, c=cmd: self.send_prompt(c))
            q_layout.addWidget(btn)

        q_layout.addStretch()
        layout.addWidget(quick_frame)

        # 3. Chat Message Stream
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(f"background-color: {CLAUDE_BG}; border: none;")

        self.chat_container = QWidget()
        self.chat_container.setStyleSheet(f"background-color: {CLAUDE_BG};")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(32, 20, 32, 20)
        self.chat_layout.setSpacing(20)
        self.chat_layout.addStretch()

        self.scroll_area.setWidget(self.chat_container)
        layout.addWidget(self.scroll_area)

        # Welcome Message showcasing ULTRON Creativity & Super Agent capabilities
        self.add_assistant_message(
            "Hey bro! Welcome to **ULTRON V1.0** — your personal AI Super Agent and creative companion.\n\n"
            "I'm here to back you up across everything on your workstation, coding, and creative projects:\n\n"
            "• **Desktop Automation:** I can move the mouse, type, launch apps, and automate tasks on screen.\n"
            "• **110 Specialists & 51 Skills:** Autonomous reasoning, code refactoring, system architecture, and security audits.\n"
            "• **REA Reverse Engineering:** Decompile PE binaries, inspect APKs, and analyze architectures with Ghidra & JADX.\n"
            "• **Multimodal & Multilingual:** Talk to me in English, Tamil, or Tanglish — via text or mic!\n\n"
            "What are we building or running today, bro? Just type a command, click a quick action, or talk to me!",
            specialist="ULTRON Companion",
            verdict="READY"
        )

        # 4. Claude-Style Centered Floating Input Card
        dock_container = QWidget()
        dock_container.setStyleSheet(f"background-color: {CLAUDE_BG}; padding: 12px 32px 20px 32px;")
        dock_layout = QVBoxLayout(dock_container)
        dock_layout.setContentsMargins(0, 0, 0, 0)

        input_card = QFrame()
        input_card.setObjectName("InputCard")
        input_card.setStyleSheet(f"""
            QFrame#InputCard {{
                background-color: {CLAUDE_INPUT_BG};
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 16px;
                padding: 10px 14px;
            }}
            QFrame#InputCard:focus-within {{
                border: 1px solid {ULTRON_ACCENT};
            }}
        """)
        card_vlayout = QVBoxLayout(input_card)
        card_vlayout.setContentsMargins(4, 4, 4, 4)
        card_vlayout.setSpacing(8)

        # Multi-line expanding text input
        self.input_edit = ClaudeInputTextEdit()
        self.input_edit.returnPressed.connect(self.on_send_clicked)
        card_vlayout.addWidget(self.input_edit)

        # Action Bar inside Input Card (bottom row)
        action_bar = QHBoxLayout()
        action_bar.setContentsMargins(0, 0, 0, 0)
        action_bar.setSpacing(8)

        # Attach Target File Button
        self.attach_btn = QPushButton("＋")
        self.attach_btn.setFixedSize(30, 30)
        self.attach_btn.setToolTip("Attach target binary, code, or media")
        self.attach_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.attach_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 8px;
                color: {CLAUDE_TEXT_MUTED};
                font-size: 15px;
            }}
            QPushButton:hover {{
                background: {CLAUDE_HOVER};
                color: #ffffff;
            }}
        """)
        self.attach_btn.clicked.connect(self.on_attach_clicked)
        action_bar.addWidget(self.attach_btn)

        # Mic Button
        self.mic_btn = QPushButton("🎙️ Voice")
        self.mic_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.mic_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 8px;
                color: {CLAUDE_TEXT_MUTED};
                font-size: 12px;
                font-weight: 500;
                padding: 4px 10px;
            }}
            QPushButton:hover {{
                background: rgba(217, 119, 6, 0.15);
                color: {ULTRON_ACCENT};
                border-color: rgba(217, 119, 6, 0.4);
            }}
        """)
        self.mic_btn.clicked.connect(self.on_mic_clicked)
        action_bar.addWidget(self.mic_btn)

        # Active Engine Badge
        engine_label = QLabel("ULTRON Core 8001  •  REA Ready")
        engine_label.setStyleSheet(f"color: {CLAUDE_TEXT_MUTED}; font-size: 11px; margin-left: 4px;")
        action_bar.addWidget(engine_label)

        action_bar.addStretch()

        # Signature Terracotta / Amber Circular Send Button
        self.send_btn = QPushButton("↑")
        self.send_btn.setFixedSize(34, 34)
        self.send_btn.setToolTip("Execute mission (Enter)")
        self.send_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {ULTRON_ACCENT};
                color: #000000;
                font-size: 18px;
                font-weight: bold;
                border: none;
                border-radius: 17px;
            }}
            QPushButton:hover {{
                background-color: {ULTRON_ACCENT_HOVER};
            }}
            QPushButton:pressed {{
                background-color: {ULTRON_ACCENT_ACTIVE};
            }}
            QPushButton:disabled {{
                background-color: rgba(255, 255, 255, 0.1);
                color: rgba(255, 255, 255, 0.3);
            }}
        """)
        self.send_btn.clicked.connect(self.on_send_clicked)
        action_bar.addWidget(self.send_btn)

        card_vlayout.addLayout(action_bar)
        dock_layout.addWidget(input_card)
        layout.addWidget(dock_container)

        return canvas

    def build_artifact_pane(self) -> QWidget:
        """Claude-style split-screen Artifacts viewer."""
        pane = QWidget()
        pane.setObjectName("ArtifactPane")
        pane.setMinimumWidth(320)
        pane.setMaximumWidth(600)
        pane.setStyleSheet(f"""
            QWidget#ArtifactPane {{
                background-color: {CLAUDE_SIDEBAR_BG};
                border-left: 1px solid {CLAUDE_BORDER};
            }}
        """)

        layout = QVBoxLayout(pane)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Artifact Header
        h_layout = QHBoxLayout()
        h_layout.setSpacing(8)

        icon_lbl = QLabel("📄")
        icon_lbl.setStyleSheet("font-size: 16px;")
        h_layout.addWidget(icon_lbl)

        self.artifact_title_lbl = QLabel("Artifact Viewer")
        self.artifact_title_lbl.setStyleSheet(f"""
            font-size: 14px;
            font-weight: 700;
            color: {CLAUDE_TEXT_PRIMARY};
        """)
        h_layout.addWidget(self.artifact_title_lbl)

        h_layout.addStretch()

        # Copy to Clipboard Button
        copy_btn = QPushButton("📋 Copy")
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CLAUDE_CARD_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 6px;
                color: {CLAUDE_TEXT_PRIMARY};
                font-size: 11px;
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background: {CLAUDE_HOVER};
            }}
        """)
        copy_btn.clicked.connect(self.copy_artifact_content)
        h_layout.addWidget(copy_btn)

        # Save to Disk Button
        save_btn = QPushButton("💾 Save")
        save_btn.setCursor(QCursor(Qt.PointingHandCursor))
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CLAUDE_CARD_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 6px;
                color: {CLAUDE_TEXT_PRIMARY};
                font-size: 11px;
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background: {CLAUDE_HOVER};
            }}
        """)
        save_btn.clicked.connect(self.save_artifact_content)
        h_layout.addWidget(save_btn)

        # Close Button
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {CLAUDE_TEXT_MUTED};
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                color: {CLAUDE_TEXT_PRIMARY};
            }}
        """)
        close_btn.clicked.connect(lambda: self.artifact_pane.hide())
        h_layout.addWidget(close_btn)

        layout.addLayout(h_layout)

        # Artifact Text Viewer
        self.artifact_view = QTextBrowser()
        self.artifact_view.setOpenExternalLinks(True)
        self.artifact_view.setStyleSheet(f"""
            QTextBrowser {{
                background-color: {CLAUDE_CODE_BG};
                border: 1px solid {CLAUDE_BORDER};
                border-radius: 10px;
                color: #e4e4e7;
                font-family: 'Consolas', 'Fira Code', monospace;
                font-size: 12px;
                line-height: 1.5;
                padding: 12px;
            }}
        """)
        layout.addWidget(self.artifact_view)

        return pane

    def toggle_sidebar(self):
        self.sidebar.setVisible(not self.sidebar.isVisible())

    def toggle_artifact_pane(self):
        self.artifact_pane.setVisible(not self.artifact_pane.isVisible())

    def on_new_mission_clicked(self):
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.chat_title.setText("Mission: Command Center")
        self.add_assistant_message(
            "Ready for new mission. All 110 specialists, 51 skills, and REA decompiler are standing by.",
            specialist="Specialist Orchestrator",
            verdict="READY"
        )
        self.artifact_pane.hide()

    def add_user_message(self, text: str):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addStretch()

        bubble = QFrame()
        bubble.setStyleSheet(f"""
            QFrame {{
                background-color: {CLAUDE_CARD_BG};
                border: 1px solid rgba(217, 119, 6, 0.4);
                border-radius: 14px;
                padding: 10px 16px;
                max-width: 620px;
            }}
            QLabel {{
                color: #ffffff;
                font-size: 14px;
                line-height: 1.4;
            }}
        """)
        b_layout = QVBoxLayout(bubble)
        b_layout.setContentsMargins(0, 0, 0, 0)

        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        b_layout.addWidget(lbl)

        row_layout.addWidget(bubble)

        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, row)
        self.scroll_to_bottom()

    def add_assistant_message(self, text: str, specialist: str = None, verdict: str = None):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(14)

        # ULTRON Avatar Badge
        avatar = QLabel("U")
        avatar.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d97706, stop:1 #f59e0b);
            color: #000000;
            font-size: 14px;
            font-weight: 900;
            border-radius: 14px;
            min-width: 28px;
            max-width: 28px;
            min-height: 28px;
            max-height: 28px;
            qproperty-alignment: AlignCenter;
            margin-top: 2px;
        """)
        row_layout.addWidget(avatar, alignment=Qt.AlignTop)

        # Message Container
        msg_container = QWidget()
        msg_layout = QVBoxLayout(msg_container)
        msg_layout.setContentsMargins(0, 0, 0, 0)
        msg_layout.setSpacing(6)

        # Top Badge row (Specialist & Quality Verdict)
        if specialist or verdict:
            badge_row = QHBoxLayout()
            badge_row.setSpacing(8)

            spec_lbl = QLabel(f"Specialist: {specialist or 'Orchestrator'}")
            spec_lbl.setStyleSheet(f"""
                color: {CLAUDE_TEXT_MUTED};
                font-size: 11px;
                font-weight: 600;
            """)
            badge_row.addWidget(spec_lbl)

            if verdict:
                v_lbl = QLabel(f"● {verdict}")
                v_lbl.setStyleSheet("color: #10b981; font-size: 10px; font-weight: 700;")
                badge_row.addWidget(v_lbl)

            badge_row.addStretch()
            msg_layout.addLayout(badge_row)

        # Formatted Rich Text Browser
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        formatted_html = self.format_markdown(text)
        browser.setHtml(formatted_html)
        browser.setStyleSheet(f"""
            QTextBrowser {{
                background-color: transparent;
                border: none;
                color: {CLAUDE_TEXT_PRIMARY};
                font-size: 14px;
                line-height: 1.6;
            }}
        """)
        browser.document().adjustSize()
        browser.setFixedHeight(int(browser.document().size().height()) + 20)
        msg_layout.addWidget(browser)

        # Extract code block into Claude-style Artifact Card if present
        code_match = re.search(r"```([a-zA-Z0-9_\-\+]*)\n(.*?)```", text, re.DOTALL)
        if code_match:
            code_lang = code_match.group(1) or "Artifact"
            code_content = code_match.group(2)

            artifact_btn = QPushButton(f"📄  View Artifact: {code_lang.upper()}  ▶")
            artifact_btn.setCursor(QCursor(Qt.PointingHandCursor))
            artifact_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {CLAUDE_CARD_BG};
                    border: 1px solid rgba(217, 119, 6, 0.4);
                    border-radius: 8px;
                    color: {ULTRON_ACCENT};
                    font-size: 12px;
                    font-weight: 600;
                    padding: 8px 14px;
                    text-align: left;
                    margin-top: 6px;
                }}
                QPushButton:hover {{
                    background-color: rgba(217, 119, 6, 0.15);
                    border-color: {ULTRON_ACCENT_HOVER};
                }}
            """)
            artifact_btn.clicked.connect(lambda checked, t=f"{code_lang.upper()} Artifact", c=code_content: self.open_artifact(t, c))
            msg_layout.addWidget(artifact_btn)

        row_layout.addWidget(msg_container)
        row_layout.addStretch()

        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, row)
        self.scroll_to_bottom()

    def open_artifact(self, title: str, content: str):
        self.active_artifact_title = title
        self.active_artifact_content = content
        self.artifact_title_lbl.setText(title)
        self.artifact_view.setPlainText(content)
        self.artifact_pane.show()
        self.main_splitter.setSizes([220, 600, 460])

    def copy_artifact_content(self):
        if self.active_artifact_content:
            clipboard = QApplication.clipboard()
            clipboard.setText(self.active_artifact_content)
            self.artifact_title_lbl.setText(f"{self.active_artifact_title}  (Copied!)")

    def save_artifact_content(self):
        if not self.active_artifact_content:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Artifact File", "artifact.txt")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.active_artifact_content)
            self.artifact_title_lbl.setText(f"{self.active_artifact_title}  (Saved!)")

    def format_markdown(self, text: str) -> str:
        escaped = html.escape(text)
        # Bold
        escaped = re.sub(r"\*\*(.*?)\*\*", r"<b style='color:#ffffff;'>\1</b>", escaped)
        # Inline code
        escaped = re.sub(
            r"`([^`]+)`",
            f"<code style='background-color:{CLAUDE_CODE_BG}; border:1px solid {CLAUDE_BORDER}; border-radius:4px; padding:2px 5px; color:#f59e0b; font-family:monospace;'>\\1</code>",
            escaped
        )
        # Headers
        escaped = re.sub(r"^###\s+(.*)$", r"<h4 style='color:#ffffff; margin:4px 0;'>\1</h4>", escaped, flags=re.MULTILINE)
        escaped = re.sub(r"^##\s+(.*)$", r"<h3 style='color:#ffffff; margin:6px 0;'>\1</h3>", escaped, flags=re.MULTILINE)
        # Bullet points
        escaped = re.sub(r"^[•\-\*]\s+(.*)$", r"&nbsp;&nbsp;•&nbsp; \1<br/>", escaped, flags=re.MULTILINE)
        # Linebreaks
        escaped = escaped.replace("\n", "<br/>")
        return f"<div style='color:{CLAUDE_TEXT_PRIMARY}; font-size:14px; font-family:Segoe UI, sans-serif;'>{escaped}</div>"

    def scroll_to_bottom(self):
        QApplication.processEvents()
        sb = self.scroll_area.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_send_clicked(self):
        text = self.input_edit.toPlainText().strip()
        if not text:
            return
        self.input_edit.clear()
        self.send_prompt(text)

    def send_prompt(self, text: str):
        self.add_user_message(text)
        self.chat_title.setText(text[:32] + ("..." if len(text) > 32 else ""))

        self.send_btn.setEnabled(False)
        self.input_edit.setEnabled(False)

        self.worker = ChatWorker(text)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.error.connect(self.on_worker_error)
        self.worker.start()

    def on_worker_finished(self, data: dict):
        self.send_btn.setEnabled(True)
        self.input_edit.setEnabled(True)
        self.input_edit.setFocus()

        reply = data.get("response") or data.get("text") or data.get("final_report") or "Mission completed successfully."
        specs = data.get("assigned_specialists") or ["specialist_software_engineering"]
        verdict = data.get("quality_verdict") or "VERIFIED"

        self.add_assistant_message(reply, specialist=specs[0], verdict=verdict)

    def on_worker_error(self, err_msg: str):
        self.send_btn.setEnabled(True)
        self.input_edit.setEnabled(True)
        self.add_assistant_message(f"⚠️ Communication notice: {err_msg}", specialist="Error Handler", verdict="FAILED")

    def on_attach_clicked(self):
        path, _ = QFileDialog.getOpenFileName(self, "Attach Target File for REA Analysis", "", "All Files (*.*)")
        if path:
            self.input_edit.setText(f"Use REA to inspect and reverse-engineer: {path}")

    def on_mic_clicked(self):
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            with sr.Microphone() as source:
                self.mic_btn.setText("🔴 Listening...")
                self.mic_btn.setStyleSheet(f"background-color: rgba(220, 38, 38, 0.35); color: #ffffff;")
                QApplication.processEvents()
                audio = r.listen(source, timeout=5, phrase_time_limit=10)
                text = r.recognize_google(audio)
                self.input_edit.setText(text)
                self.on_send_clicked()
        except Exception as e:
            self.add_assistant_message(f"🎙️ Microphone notice: {e}", specialist="Voice Handler")
        finally:
            self.mic_btn.setText("🎙️ Voice")
            self.mic_btn.setStyleSheet("")


def main():
    app = QApplication(sys.argv)
    window = UltronClaudeDesktop()
    window.show()
    window.raise_()
    window.activateWindow()

    # Force window to foreground and center on screen
    try:
        import ctypes
        hwnd = int(window.winId())
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(hwnd)
        
        # Center on primary screen
        screen = app.primaryScreen().geometry()
        x = max(0, (screen.width() - window.width()) // 2)
        y = max(0, (screen.height() - window.height()) // 2)
        window.move(x, y)
    except Exception:
        pass

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
