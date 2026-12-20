"""Native file selection. Rendering, audit and mutation use the public Python API."""

import json
import os
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from . import Profile, audit, convert, extract, finalize, format_doc, inspect, plan
from .policy_editor import configure
from .review import save


def launch():
    root = tk.Tk()
    root.title("DocxFoundry  /  Word 文档工坊")
    root.geometry("950x735")
    root.minsize(830, 630)
    root.configure(bg="#f0f3f6")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        "TButton",
        padding=(12, 8),
        background="#ffffff",
        foreground="#142f42",
        font=("Microsoft YaHei UI", 10),
    )
    style.configure("Accent.TButton", background="#006b59", foreground="white")
    style.map("Accent.TButton", background=[("active", "#155649")])
    style.configure("TFrame", background="#f0f3f6")
    style.configure(
        "TLabel", background="#f0f3f6", foreground="#1a3548", font=("Microsoft YaHei UI", 10)
    )
    tk.Label(
        root,
        text="DocxFoundry    /    Word 文档工坊",
        anchor="w",
        padx=26,
        pady=14,
        font=("Segoe UI", 17, "bold"),
        background="#16283f",
        foreground="white",
    ).pack(fill="x")
    frame = ttk.Frame(root, padding=22)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(6, weight=1)
    source, config = tk.StringVar(), tk.StringVar()
    status = tk.StringVar(value="从 DOCX 提取规范草稿，或选择已有规范检查 PDF。")
    pool = ThreadPoolExecutor(max_workers=1)
    busy = False

    def select(var, ext):
        value = filedialog.askopenfilename(filetypes=[("文档", ext)])
        if value:
            var.set(value)

    for i, (name, var, ext) in enumerate(
        [("文稿或成品", source, "*.docx *.pdf *.md"), ("排版规范", config, "*.yaml *.yml *.json")]
    ):
        ttk.Label(frame, text=name).grid(row=i, column=0, sticky="w")
        ttk.Entry(frame, textvariable=var, font=("Segoe UI", 10)).grid(
            row=i, column=1, padx=10, pady=8, ipady=6, sticky="ew"
        )
        ttk.Button(frame, text="选择文件", command=lambda v=var, e=ext: select(v, e)).grid(
            row=i, column=2
        )
    ttk.Button(frame, text="新建或调整规范", command=lambda: configure(root, config)).grid(
        row=2, column=1, sticky="w"
    )
    bar = ttk.Frame(frame)
    bar.grid(row=3, column=0, columnspan=3, sticky="ew", pady=14)
    ttk.Label(frame, textvariable=status, wraplength=635).grid(row=5, columnspan=3, sticky="w", pady=8)
    box = ScrolledText(
        frame, relief="flat", padx=15, pady=12, wrap="word", font=("Consolas", 11), fg="#173449"
    )
    box.grid(row=6, column=0, columnspan=3, sticky="nsew")
    box.insert(
        "end",
        "01   选择文稿，检查分节、原生公式和图表。\n\n02   对照文字要求和截图，确认提取的 YAML 规范。\n\n03   预览排版计划，再保存到新文件。\n\n04   用 Word 导出或选择 PDF，查看可交互的逐页报告。\n\nWord 导出仅用于可信文件。所有文件在本机处理。",
    )

    def finished(f):
        nonlocal busy
        busy = False
        try:
            value, link = f.result()
            box.delete("1.0", "end")
            box.insert("end", json.dumps(value, ensure_ascii=False, indent=2, default=str))
            status.set("操作完成。原文件未改动。")
            if link:
                webbrowser.open(link.resolve().as_uri())
        except Exception as exc:
            status.set("操作未完成　" + str(exc)[:160])

    conversions = {
        "Word → PDF · LaTeX 学术重排": "latex",
        "Word → PDF · LibreOffice": "office",
        "PDF → Word · 还原表格与版面": "layout",
        "PDF → Word · 可编辑文字": "text",
        "PDF → Word · 原页图像": "facsimile",
        "PDF → Word · OCR 识别": "ocr",
        "Word → Markdown": "markdown",
        "Markdown → Word": "compose",
    }
    if os.name == "nt":
        conversions = {
            "Word → PDF · 原生版式": "word",
            "PDF → Word · Word 重排": "reflow",
            **conversions,
        }
    from .conversion import ROUTES

    actions = ttk.Frame(frame)
    actions.grid(row=4, column=0, columnspan=3, sticky="ew")
    choice = ttk.Combobox(actions, values=list(conversions), state="readonly", width=38)
    choice.current(0)
    choice.pack(side="left")
    ttk.Button(actions, text="转换另存", command=lambda: work("转换")).pack(side="left", padx=8)
    ttk.Label(actions, text="OCR 语言").pack(side="left")
    language = tk.StringVar(value="eng")
    ttk.Entry(actions, textvariable=language, width=14).pack(side="left", padx=8)

    def work(action):
        nonlocal busy
        if busy:
            return
        src = Path(source.get())
        if not src.is_file():
            status.set("请先选择输入文件。")
            return
        prof = Path(config.get())
        mode = conversions[choice.get()]
        lang = language.get()
        if action not in ("检查文稿", "提取规范", "转换") and not prof.is_file():
            status.set("请选择已核对的排版规范。")
            return
        ext = {"提取规范": ".yaml", "排版另存": ".docx", "检查 PDF": ".html"}
        if action == "转换":
            suffix, target = ROUTES[mode]
            if src.suffix.lower() != suffix:
                status.set("当前转换需要 " + suffix + " 文件。")
                return
            ext[action] = target
        dest = None
        if action in ext:
            value = filedialog.asksaveasfilename(
                defaultextension=ext[action], initialfile=src.stem + "-review" + ext[action]
            )
            if not value:
                return
            dest = Path(value)
        if action == "Word 导出":
            folder = filedialog.askdirectory()
            if not folder:
                return
            dest = Path(folder) / (src.stem + "-release")

        def run():
            if action == "检查文稿":
                return inspect(src), None
            if action == "预览改动":
                return plan(src, Profile.load(prof)), None
            if dest is None:
                raise ValueError("Choose a new destination")
            if action == "转换":
                return convert(src, dest, mode, language=lang), dest
            if action == "提取规范":
                rule = extract(src)
                rule.dump(dest)
                root.after(0, config.set, str(dest))
                return rule.model_dump(mode="json", exclude_none=True), None
            rule = Profile.load(prof)
            if action == "排版另存":
                report = format_doc(src, rule, dest)
                root.after(0, source.set, str(dest))
                return report, None
            pdf = finalize(src, dest) if action == "Word 导出" else src
            html = dest / "review.html" if action == "Word 导出" else dest
            report = audit(pdf, rule, images=True)
            save(report, html)
            report.pop("pages")
            return report, html

        busy = True
        status.set("正在处理…")
        future = pool.submit(run)
        future.add_done_callback(lambda f: root.after(0, finished, f))

    for name in ["检查文稿", "提取规范", "预览改动", "排版另存", "检查 PDF"] + (
        ["Word 导出"] if os.name == "nt" else []
    ):
        ttk.Button(
            bar,
            text=name,
            command=lambda n=name: work(n),
            style="Accent.TButton" if name in ("检查 PDF", "排版另存") else "TButton",
        ).pack(side="left", padx=3)

    def close():
        if busy:
            status.set("请等待本次操作完成。")
        else:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()
    pool.shutdown()
