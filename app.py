"""Desktop GUI for GBK / UTF-8 mojibake conversion inspired by 《千禧年网络怪谈13》."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from converter import ConversionResult, convert_text


def _enable_dpi_awareness() -> None:
    """Enable crisp DPI scaling on Windows."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _run_self_test() -> int:
    """Verify converter logic and tkinter availability without opening a window."""
    r1 = convert_text("褰诲簳榛戜簡")
    assert r1.mode == "mojibake_to_normal" and r1.output == "彻底黑了", r1

    r2 = convert_text("彻底黑了")
    assert r2.mode == "normal_to_mojibake" and r2.output == "褰诲簳榛戜簡", r2

    r3 = convert_text("周围忽然变得褰诲簳榛戜簡！")
    assert r3.mode == "mixed_to_normal" and r3.output == "周围忽然变得彻底黑了！", r3

    r4 = convert_text("什么")
    assert r4.mode == "normal_to_mojibake", r4

    assert hasattr(tk, "Tk") and hasattr(ttk, "Scrollbar")
    return 0


class MojibakeConverterApp:
    """Retro-clean Windows utility UI for automatic GBK / UTF-8 conversion."""

    _MODE_COLORS = {
        "empty": ("#E4E4E4", "#555555"),
        "ascii_only": ("#E6E8EB", "#4B5563"),
        "mojibake_to_normal": ("#DCFCE7", "#166534"),
        "mixed_to_normal": ("#DBEAFE", "#1E40AF"),
        "normal_to_mojibake": ("#FEF3C7", "#92400E"),
    }

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("转码器 - GBK / UTF-8 乱码转换")
        self.root.configure(bg="#F0F0F0")
        self.root.minsize(420, 440)
        self._center_window(540, 600)

        self._debounce_id: str | None = None
        self._copy_reset_id: str | None = None
        self._last_result = convert_text("")

        self.ui_font = self._pick_font(10)
        self.bold_font = self._pick_font(10, weight="bold")
        self.small_font = self._pick_font(9)
        self.text_font = self._pick_font(11)

        self._configure_styles()
        self._build_ui()
        self._bind_events()
        self._apply_result("", self._last_result)

    def _pick_font(self, size: int, weight: str = "normal") -> tkfont.Font:
        available = set(tkfont.families(self.root))
        for family in ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun", "TkDefaultFont"):
            if family in available or family == "TkDefaultFont":
                return tkfont.Font(root=self.root, family=family, size=size, weight=weight)
        return tkfont.Font(root=self.root, size=size, weight=weight)

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max((sw - width) // 2, 0)
        y = max((sh - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        for theme in ("vista", "winnative", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        style.configure("App.TFrame", background="#F0F0F0")
        style.configure("App.TButton", font=self.small_font, padding=(8, 3))

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = tk.Frame(self.root, bg="#F0F0F0", padx=10, pady=8)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        main.rowconfigure(4, weight=1)

        # Top header: input label + paste/clear buttons
        in_header = tk.Frame(main, bg="#F0F0F0")
        in_header.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        in_header.columnconfigure(0, weight=1)

        tk.Label(
            in_header,
            text="输入（支持乱码 / 正常文字 / 混合文本）：",
            bg="#F0F0F0",
            fg="#1F2937",
            font=self.bold_font,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        in_btns = tk.Frame(in_header, bg="#F0F0F0")
        in_btns.grid(row=0, column=1, sticky="e")
        ttk.Button(in_btns, text="粘贴", style="App.TButton", command=self._paste_input).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(in_btns, text="清空", style="App.TButton", command=self._clear_input).pack(
            side=tk.LEFT
        )

        # Top text box (input)
        in_box_frame = tk.Frame(main, bg="#A0A0A0", bd=1, relief=tk.FLAT)
        in_box_frame.grid(row=1, column=0, sticky="nsew")
        in_box_frame.columnconfigure(0, weight=1)
        in_box_frame.rowconfigure(0, weight=1)

        self.input_text = tk.Text(
            in_box_frame,
            wrap=tk.WORD,
            undo=True,
            font=self.text_font,
            bg="#FFFFFF",
            fg="#111827",
            insertbackground="#111827",
            relief=tk.FLAT,
            padx=8,
            pady=6,
            borderwidth=0,
        )
        self.input_text.grid(row=0, column=0, sticky="nsew")
        in_scroll = ttk.Scrollbar(in_box_frame, orient=tk.VERTICAL, command=self.input_text.yview)
        in_scroll.grid(row=0, column=1, sticky="ns")
        self.input_text.configure(yscrollcommand=in_scroll.set)

        # Middle status & action bar
        mid_bar = tk.Frame(main, bg="#F0F0F0")
        mid_bar.grid(row=2, column=0, sticky="ew", pady=8)
        mid_bar.columnconfigure(0, weight=1)

        self.mode_badge = tk.Label(
            mid_bar,
            text="等待输入...",
            font=self.small_font,
            padx=8,
            pady=3,
            anchor="w",
        )
        self.mode_badge.grid(row=0, column=0, sticky="w")

        mid_btns = tk.Frame(mid_bar, bg="#F0F0F0")
        mid_btns.grid(row=0, column=1, sticky="e")
        self.copy_btn = ttk.Button(
            mid_btns, text="复制结果", style="App.TButton", command=self._copy_output
        )
        self.copy_btn.pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            mid_btns, text="结果填入输入", style="App.TButton", command=self._swap_output_to_input
        ).pack(side=tk.LEFT)

        # Bottom header: output label + optional lossy warning
        out_header = tk.Frame(main, bg="#F0F0F0")
        out_header.grid(row=3, column=0, sticky="ew", pady=(0, 4))
        out_header.columnconfigure(1, weight=1)

        tk.Label(
            out_header,
            text="输出：",
            bg="#F0F0F0",
            fg="#1F2937",
            font=self.bold_font,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.lossy_label = tk.Label(
            out_header,
            text="",
            bg="#F0F0F0",
            fg="#B45309",
            font=self.small_font,
            anchor="w",
        )
        self.lossy_label.grid(row=0, column=1, sticky="w")

        # Bottom text box (output, read-only)
        out_box_frame = tk.Frame(main, bg="#A0A0A0", bd=1, relief=tk.FLAT)
        out_box_frame.grid(row=4, column=0, sticky="nsew")
        out_box_frame.columnconfigure(0, weight=1)
        out_box_frame.rowconfigure(0, weight=1)

        self.output_text = tk.Text(
            out_box_frame,
            wrap=tk.WORD,
            font=self.text_font,
            bg="#FAFAFA",
            fg="#111827",
            relief=tk.FLAT,
            padx=8,
            pady=6,
            borderwidth=0,
            state="disabled",
        )
        self.output_text.grid(row=0, column=0, sticky="nsew")
        out_scroll = ttk.Scrollbar(out_box_frame, orient=tk.VERTICAL, command=self.output_text.yview)
        out_scroll.grid(row=0, column=1, sticky="ns")
        self.output_text.configure(yscrollcommand=out_scroll.set)

        # Bottom sunken status bar
        self.status_bar = tk.Label(
            self.root,
            text="编码: GBK/GB18030 ↔ UTF-8  |  输入: 0 字  |  输出: 0 字",
            bg="#E8E8E8",
            fg="#374151",
            font=self.small_font,
            anchor="w",
            relief=tk.SUNKEN,
            bd=1,
            padx=8,
            pady=3,
        )
        self.status_bar.grid(row=1, column=0, sticky="ew")

        # Context menus
        self.input_menu = tk.Menu(self.root, tearoff=0, font=self.small_font)
        self.input_menu.add_command(label="剪切", command=lambda: self.input_text.event_generate("<<Cut>>"))
        self.input_menu.add_command(label="复制", command=lambda: self.input_text.event_generate("<<Copy>>"))
        self.input_menu.add_command(label="粘贴", command=self._paste_input)
        self.input_menu.add_separator()
        self.input_menu.add_command(label="全选", command=lambda: self._select_all(self.input_text))
        self.input_menu.add_command(label="清空", command=self._clear_input)

        self.output_menu = tk.Menu(self.root, tearoff=0, font=self.small_font)
        self.output_menu.add_command(label="复制", command=self._copy_output_selection_or_all)
        self.output_menu.add_command(label="全选", command=lambda: self._select_all(self.output_text))

        self.input_text.focus_set()

    def _bind_events(self) -> None:
        self.input_text.bind("<<Modified>>", self._on_input_modified)
        self.input_text.bind("<Control-a>", lambda _e: self._select_all(self.input_text))
        self.input_text.bind("<Control-A>", lambda _e: self._select_all(self.input_text))
        self.input_text.bind("<Button-3>", lambda e: self._show_menu(self.input_menu, e))

        self.output_text.bind("<Button-1>", lambda _e: self.output_text.focus_set())
        self.output_text.bind("<Control-a>", lambda _e: self._select_all(self.output_text))
        self.output_text.bind("<Control-A>", lambda _e: self._select_all(self.output_text))
        self.output_text.bind("<Control-c>", lambda _e: self._copy_output_selection_or_all())
        self.output_text.bind("<Control-C>", lambda _e: self._copy_output_selection_or_all())
        self.output_text.bind("<Button-3>", lambda e: self._show_menu(self.output_menu, e))

    def _show_menu(self, menu: tk.Menu, event: tk.Event) -> None:
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _select_all(self, widget: tk.Text) -> str:
        widget.tag_add("sel", "1.0", "end-1c")
        widget.mark_set("insert", "end-1c")
        widget.focus_set()
        return "break"

    def _on_input_modified(self, _event: tk.Event | None = None) -> None:
        if not self.input_text.edit_modified():
            return
        self.input_text.edit_modified(False)
        if self._debounce_id is not None:
            self.root.after_cancel(self._debounce_id)
        self._debounce_id = self.root.after(60, self._run_conversion)

    def _get_input_value(self) -> str:
        return self.input_text.get("1.0", "end-1c")

    def _run_conversion(self) -> None:
        self._debounce_id = None
        src = self._get_input_value()
        result = convert_text(src)
        self._apply_result(src, result)

    def _apply_result(self, src: str, result: ConversionResult) -> None:
        self._last_result = result
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", tk.END)
        if result.output:
            self.output_text.insert("1.0", result.output)
        self.output_text.configure(state="disabled")

        bg, fg = self._MODE_COLORS.get(result.mode, ("#E4E4E4", "#374151"))
        self.mode_badge.configure(text=result.status_label, bg=bg, fg=fg)

        if result.has_lossy_fffd:
            self.lossy_label.configure(text="（源文本含损坏字节 ，已尽力还原）")
        else:
            self.lossy_label.configure(text="")

        self.status_bar.configure(
            text=(
                f"编码: GBK/GB18030 ↔ UTF-8  |  "
                f"输入: {len(src)} 字  |  "
                f"输出: {len(result.output)} 字"
            )
        )

    def _paste_input(self) -> None:
        try:
            clip = self.root.clipboard_get()
        except tk.TclError:
            return
        try:
            self.input_text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        self.input_text.insert(tk.INSERT, clip)

    def _clear_input(self) -> None:
        self.input_text.delete("1.0", tk.END)
        self._run_conversion()
        self.input_text.focus_set()

    def _copy_output(self) -> None:
        out = self._last_result.output
        if not out:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(out)
        self.root.update_idletasks()
        self.copy_btn.configure(text="已复制")
        if self._copy_reset_id is not None:
            self.root.after_cancel(self._copy_reset_id)
        self._copy_reset_id = self.root.after(1200, lambda: self.copy_btn.configure(text="复制结果"))

    def _copy_output_selection_or_all(self) -> str:
        try:
            selected = self.output_text.get("sel.first", "sel.last")
        except tk.TclError:
            selected = ""
        text_to_copy = selected if selected else self._last_result.output
        if text_to_copy:
            self.root.clipboard_clear()
            self.root.clipboard_append(text_to_copy)
            self.root.update_idletasks()
        return "break"

    def _swap_output_to_input(self) -> None:
        out = self._last_result.output
        if not out:
            return
        self.input_text.delete("1.0", tk.END)
        self.input_text.insert("1.0", out)
        self._run_conversion()


def main() -> int:
    if "--self-test" in sys.argv:
        return _run_self_test()

    _enable_dpi_awareness()
    root = tk.Tk()
    MojibakeConverterApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
