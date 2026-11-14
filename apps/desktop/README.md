# ULTRON native desktop shell

`ultron_desktop.py` is the local Windows control surface for the existing ULTRON backend and web studio.

- It starts the existing local supervisor only when the API is not already online.
- Its main window shows the live command stream, specialist registry, model/node state, device count, and emergency stop.
- Minimizing the main window leaves a small, topmost command overlay available across the desktop.
- The overlay sends commands to the same Command Centre API as the main UI. It does not contain a separate chatbot or agent implementation.
- **Open full web studio** opens the existing complete creator interface, including browser speech input/output.

Run from source:

```powershell
python apps\desktop\ultron_desktop.py
```

Build the executable:

```powershell
python apps\desktop\build_desktop.py
```

The output is `apps\desktop\dist\ULTRON.exe`. The executable is a local workspace launcher: when moved outside this repository, set `ULTRON_WORKSPACE` to the full workspace path.
