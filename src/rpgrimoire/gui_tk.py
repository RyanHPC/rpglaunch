"""Tkinter fallback interface."""

import threading
import queue
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from . import config, launcher, library

ICON = Path(__file__).with_name('ui') / 'assets' / 'rpgrimoire.png'


def main(cfg):
    games = library.load_index()
    synced = library.snapshot(games)
    root = tk.Tk()
    root.title("RPGrimoire (simple mode)")
    try:
        root.iconphoto(True, tk.PhotoImage(file=str(ICON)))
    except tk.TclError:
        pass  # an old Tk without PNG support: the window just has no icon
    if config.PROBLEMS:
        messagebox.showwarning("RPGrimoire", "\n".join(config.PROBLEMS))
    root.report_callback_exception = lambda t, e, tb: messagebox.showerror(
        "RPGrimoire", f"{e}\n{config.LOG_FILE}"
    )
    root.geometry("720x480")
    frame = ttk.Frame(root, padding=8)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=("n", "e", "m"), show="headings")
    for col, text, w in (
        ("n", "Game", 360),
        ("e", "Engine", 180),
        ("m", "Cutscenes", 90),
    ):
        tree.heading(col, text=text)
        tree.column(col, width=w)
    tree.pack(fill="both", expand=True)

    def fill():
        tree.delete(*tree.get_children())
        for g in sorted(games, key=lambda x: x.name.lower()):
            tree.insert(
                "",
                "end",
                iid=g.gid,
                values=(g.title, g.label, g.movie_count if g.has_movies else "-"),
            )

    running = set()
    stop = threading.Event()
    scanning = False
    events = queue.SimpleQueue()

    def dispatch():
        root.after(80, dispatch)
        while not events.empty():
            fn, result = events.get()
            fn(result)

    dispatch()

    def play(_e=None):
        sel = tree.selection()
        g = next((x for x in games if sel and x.gid == sel[0]), None)
        if g is None or running or scanning:
            return

        running.add(g.gid)

        def finished(code):
            running.discard(g.gid)
            library.persist(games, synced)
            if code:
                root.after(
                    0,
                    lambda: messagebox.showwarning(
                        "RPGrimoire", f"{g.name} exit {code}. Log: {config.LOG_FILE}"
                    ),
                )

        def work():
            code = -1
            try:
                code = launcher.run(g, cfg)
            except Exception as exc:
                code = str(exc)
            finally:
                events.put((finished, code))

        threading.Thread(target=work, daemon=False).start()

    def rescan():
        nonlocal scanning
        if scanning:
            stop.set()
            return
        if running:
            messagebox.showinfo("RPGrimoire", "Close running games before scanning")
            return
        scanning = True
        stop.clear()
        scan_button.configure(text="Cancel")
        count = 0

        def visit(folder):
            nonlocal count
            count += 1
            if count % 16 == 1:
                events.put(
                    (lambda n: scan_button.configure(text=f"Cancel · {n}"), count)
                )
            return not stop.is_set()

        def finish(result):
            nonlocal scanning, games
            scanning = False
            scan_button.configure(text="Scan")
            if isinstance(result, Exception):
                messagebox.showwarning("RPGrimoire", f"{result}\nLog: {config.LOG_FILE}")
            elif not stop.is_set():
                games = library.merge(games, result)
                library.persist(games, synced)
                fill()

        def scan():
            try:
                result = library.scan(cfg, visit)
            except Exception as exc:
                result = exc
            events.put((finish, result))

        threading.Thread(target=scan, daemon=False).start()

    bar = ttk.Frame(root, padding=(8, 0, 8, 8))
    bar.pack(fill="x")
    ttk.Button(bar, text="Play", command=play).pack(side="left")
    scan_button = ttk.Button(bar, text="Scan", command=rescan)
    scan_button.pack(side="left", padx=6)
    tree.bind("<Double-1>", play)
    fill()
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: (
            messagebox.showwarning(
                "RPGrimoire", "Close the game or finish scanning first"
            )
            if running or scanning
            else root.destroy()
        ),
    )
    root.mainloop()
    return 0
