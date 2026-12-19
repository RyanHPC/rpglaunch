"""Tkinter fallback interface."""
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from . import launcher, library


def main(cfg):
    games = library.load_index()
    root = tk.Tk()
    root.title("RPGLaunch (simple mode)")
    root.geometry("720x480")
    frame = ttk.Frame(root, padding=8)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=("n", "e", "m"), show="headings")
    for col, text, w in (("n", "Game", 360), ("e", "Engine", 180),
                         ("m", "Cutscenes", 90)):
        tree.heading(col, text=text)
        tree.column(col, width=w)
    tree.pack(fill="both", expand=True)

    def fill():
        tree.delete(*tree.get_children())
        for g in sorted(games, key=lambda x: x.name.lower()):
            tree.insert("", "end", iid=g.gid, values=(
                g.name, g.label, g.movie_count if g.has_movies else "-"))

    running = set()

    def play(_e=None):
        sel = tree.selection()
        g = next((x for x in games if sel and x.gid == sel[0]), None)
        if g is None or g.gid in running:
            return

        running.add(g.gid)

        def finished(code):
            running.discard(g.gid)
            library.save_index(games)
            if code == -1:
                root.after(0, lambda: messagebox.showwarning(
                    "RPGLaunch", f"{g.name} did not open. Check the log."))
        def work():
            code = -1
            try:
                code = launcher.run(g, cfg)
            finally:
                root.after(0, finished, code)
        threading.Thread(target=work, daemon=True).start()

    def rescan():
        nonlocal games
        if running:
            messagebox.showinfo("RPGLaunch", "Close running games before scanning")
            return
        games = library.merge(games, library.scan(cfg))
        library.save_index(games)
        fill()

    bar = ttk.Frame(root, padding=(8, 0, 8, 8))
    bar.pack(fill="x")
    ttk.Button(bar, text="Play", command=play).pack(side="left")
    ttk.Button(bar, text="Scan", command=rescan).pack(side="left", padx=6)
    tree.bind("<Double-1>", play)
    fill()
    root.mainloop()
    return 0
