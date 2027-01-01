import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog
from urllib.parse import urlsplit, parse_qs

def video_url(raw):
    raw = raw.strip()
    u = urlsplit(raw if "://" in raw else "https://" + raw)
    parts = u.path.strip("/").split("/")
    if u.scheme not in ("http", "https"):
        return
    if u.hostname in ("youtu.be", "www.youtu.be"):
        key = parts[0]
    elif u.hostname in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if parts == ["watch"]:
            key = parse_qs(u.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in ("shorts", "live", "embed"):
            key = parts[1]
        else:
            return
    else:
        return
    if re.fullmatch(r"[a-zA-Z0-9_-]{11}", key):
        return "https://www.youtube.com/watch?v=" + key

def command(url, folder, quality):
    limit = "" if quality == "Best" else "[height<=" + quality[:-1] + "]"
    fmt = "bv*" + limit + "+ba/b" + limit
    return [sys.executable, "-u", "-m", "yt_dlp", "--ignore-config",
            "--js-runtimes", "node", "--no-playlist", "--windows-filenames",
            "--newline", "--no-color", "--concurrent-fragments", "8",
            "--no-overwrites", "--trim-filenames", "150", "-f", fmt,
            "--merge-output-format", "mkv", "-P", folder,
            "-o", "%(title)s [%(id)s].%(ext)s",
            "--progress-template", "download:STAT %(progress._percent_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s",
            "--print", "after_move:FILE %(filepath)s", "--no-simulate", url]

def worker(args, events):
    error = "Download failed. Check the link and connection."
    path = ""
    try:
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, PYTHONIOENCODING="utf-8")) as proc:
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("STAT "):
                    events.put(("progress", line[5:].strip()))
                elif line.startswith("FILE "):
                    path = line[5:]
                elif line.startswith("[Merger]"):
                    events.put(("progress", "Joining video and audio..."))
                elif "ERROR:" in line:
                    error = line
            code = proc.wait()
        events.put(("done", path) if not code and path else ("error", error))
    except OSError as exc:
        events.put(("error", str(exc)))

def main():
    root = tk.Tk()
    root.title("QuickTube")
    root.resizable(False, False)
    panel = ttk.Frame(root, padding=24)
    panel.pack()
    events = queue.Queue()
    folder = tk.StringVar(value=str(Path.home() / "Downloads"))
    status = tk.StringVar(value="Ready")
    ttk.Label(panel, text="QuickTube", font=("Segoe UI", 21, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Paste a YouTube video or Shorts link").pack(anchor="w", pady=(14,5))
    link = ttk.Entry(panel, width=68, font=("Segoe UI", 11))
    link.pack(fill="x")
    link.focus()
    row = ttk.Frame(panel)
    row.pack(fill="x", pady=14)
    quality = ttk.Combobox(row, values=["Best","1080p","720p","480p"], state="readonly", width=10)
    quality.current(1)
    quality.pack(side="left")
    def choose():
        selected = filedialog.askdirectory()
        if selected:
            folder.set(selected)
    browse = ttk.Button(row, text="Change folder", command=choose)
    browse.pack(side="right")
    ttk.Label(panel, textvariable=folder, wraplength=520).pack(anchor="w")
    bar = ttk.Progressbar(panel)
    bar.pack(fill="x", pady=(18,6))
    ttk.Label(panel, textvariable=status, wraplength=520).pack(anchor="w")
    def busy(active):
        for item in (start, browse, link):
            item.configure(state="disabled" if active else "normal")
        quality.configure(state="disabled" if active else "readonly")
    def begin():
        try:
            url = video_url(link.get())
        except ValueError:
            url = None
        if not url:
            status.set("Enter a valid YouTube video link.")
            return
        busy(True)
        status.set("Getting video details...")
        bar["value"] = 0
        threading.Thread(target=worker, args=(command(url, folder.get(), quality.get()), events), daemon=True).start()
        root.after(100, poll)
    def poll():
        while not events.empty():
            kind, msg = events.get()
            if kind == "progress":
                status.set(msg)
                match = re.match(r"([0-9.]+)%", msg)
                if match:
                    bar["value"] = float(match[1])
            else:
                busy(False)
                bar["value"] = 100 if kind == "done" else 0
                status.set("Saved " + msg if kind == "done" else msg)
                return
        root.after(100, poll)
    start = ttk.Button(panel, text="Download video", command=begin)
    start.pack(fill="x", pady=(16,6), ipady=6)
    def open_folder():
        try:
            os.startfile(folder.get())
        except OSError as exc:
            status.set(str(exc))
    ttk.Button(panel, text="Open folder", command=open_folder).pack(anchor="e")
    root.bind("<Return>", lambda e: start.invoke())
    root.mainloop()

if __name__ == "__main__":
    main()
