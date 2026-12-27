import calendar
import cmath
import datetime
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import flet as ft


def hash_pin(pin: str) -> str:
    return hashlib.sha256(pin.encode("utf-8")).hexdigest()


def open_path_or_url(path: str):
    """Open a local PDF/image path or web URL using the OS default handler."""
    path = (path or "").strip()
    if not path:
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


# Solid #RRGGBB hex pairs (avoids Flet's #AARRGGBB interpretation)
ACCENT_PALETTES = {
    "Electric Blue": ("#3b82f6", "#172554", ft.Colors.BLUE),
    "Cyan": ("#06b6d4", "#083344", ft.Colors.CYAN),
    "Violet": ("#8b5cf6", "#2e1065", ft.Colors.DEEP_PURPLE),
    "Amber": ("#f59e0b", "#451a03", ft.Colors.AMBER),
    "Coral": ("#fb7185", "#4c0519", ft.Colors.PINK),
}

BADGE_COLORS = {
    "blue": ("#60a5fa", "#172554"),
    "cyan": ("#22d3ee", "#083344"),
    "violet": ("#a78bfa", "#2e1065"),
    "amber": ("#fbbf24", "#451a03"),
    "rose": ("#fb7185", "#4c0519"),
    "teal": ("#2dd4bf", "#042f2e"),
}


def main(page: ft.Page):
    page.title = "knest"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.window.width = 414
    page.window.height = 850

    # -------------------- PERSISTENT STORAGE --------------------
    DATA_FILE = "hub_mobile_data.json"

    def _read_all():
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def load(key, default):
        return _read_all().get(key, default)

    def save(key, val):
        data = _read_all()
        data[key] = val
        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except OSError:
            pass

    today = datetime.date.today()
    state = {
        "user_name": load("user_name", "Kirthik"),
        "profile_pic": load("profile_pic", ""),
        "accent_name": load("accent_name", "Electric Blue"),
        "notes": load("notes", []),
        "reminders": load("reminders", []),      # [{"date": "YYYY-MM-DD", "text": "...", "source": "..."}]
        "transactions": load("transactions", []),
        "docs": load("docs", []),                # [{"type": "...", "number": "...", "file": "..."}]
        "passwords": load("passwords", []),
        "tickets": load("tickets", []),          # [{"type": "...", "title": "...", "ref": "...", "date": "..."}]
        "pdf_links": load("pdf_links", []),      # [{"folder": "Root/...", "title": "...", "path": "..."}]
        "pdf_folders": load("pdf_folders", []),  # ["Root/Academics", "Root/Academics/Sem 2", ...]
        "pdf_cwd": "Root",
        "photos": load("photos", []),            # [{"title": "...", "path": "..."}]
        "vault_pin": load("vault_pin", ""),
        "vault_unlocked": False,
        "reveal_docs": False,
        "reveal_pwds": False,
        "tools_sub": 0,   # 0=Calc, 1=Circuit, 2=Timer, 3=Units
        "notes_sub": 0,   # 0=Calendar, 1=Notes
        "vault_sub": 0,   # 0=IDs, 1=Passwords, 2=Tickets, 3=PDFs, 4=Photos
        "cal_year": today.year,
        "cal_month": today.month,
        "cal_selected": today.isoformat(),
        "calc_expr": "",
        "calc_history": [],
        "sw_running": False,
        "sw_start": 0.0,
        "sw_elapsed": 0.0,
        "sw_laps": [],
    }

    SURFACE = "#090d16"
    CARD_BG = "#111827"
    CARD_ALT = "#1a2234"
    BORDER = "#263248"
    TEXT_MUTED = "#94a3b8"

    def accent():
        return ACCENT_PALETTES.get(state["accent_name"], ACCENT_PALETTES["Electric Blue"])[0]

    def accent_bg():
        return ACCENT_PALETTES.get(state["accent_name"], ACCENT_PALETTES["Electric Blue"])[1]

    def apply_theme():
        seed = ACCENT_PALETTES.get(state["accent_name"], ACCENT_PALETTES["Electric Blue"])[2]
        page.theme = ft.Theme(color_scheme_seed=seed)
        page.bgcolor = SURFACE

    apply_theme()
    content_area = ft.Container(expand=True, padding=16)

    def toast(msg):
        snack = ft.SnackBar(ft.Text(msg, color="white"), bgcolor=accent(), duration=2200)
        page.overlay.append(snack)
        snack.open = True
        page.update()

    # -------------------- FILE PICKER HELPER (Flet 1.0+ Fixed) --------------------
    def pick_file(callback, extensions=None):
        """Uses native OS dialog on desktop to avoid Unknown control: FilePicker."""
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            if extensions:
                pat = " ".join(f"*.{ext.lstrip('.')}" for ext in extensions)
                ftypes = [("Supported Files", pat), ("All Files", "*.*")]
            else:
                ftypes = [("All Files", "*.*")]
            path = filedialog.askopenfilename(title="Select File", filetypes=ftypes)
            root.destroy()
            if path:
                callback(path)
        except Exception as ex:
            toast(f"Could not open file picker: {ex}")

    # Flet 1.0+ deprecation-free border helper
    def rounded_border(color=BORDER, radius=12, width=1):
        return ft.OutlineInputBorder(
            border_radius=radius,
            side=ft.BorderSide(width=width, color=color),
        )

    def styled_input(label, **kwargs):
        return ft.TextField(
            label=label,
            border=rounded_border(BORDER, 12, 1),
            bgcolor="#0d1320",
            text_size=13,
            **kwargs,
        )

    def styled_dropdown(label, value, options, **kwargs):
        return ft.Dropdown(
            label=label,
            value=value,
            options=[ft.dropdown.Option(o) for o in options],
            border=rounded_border(BORDER, 12, 1),
            bgcolor="#0d1320",
            text_size=13,
            **kwargs,
        )

    def pill(text, fg, bg):
        return ft.Container(
            content=ft.Text(text, size=10, weight=ft.FontWeight.BOLD, color=fg),
            bgcolor=bg,
            border_radius=20,
            padding=ft.Padding.symmetric(horizontal=9, vertical=3),
        )

    def bento_tile(title, subtitle, icon, badge, color_key, on_click):
        fg, bg = BADGE_COLORS[color_key]
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(icon, color=fg, size=20),
                                bgcolor=bg,
                                border_radius=12,
                                padding=9,
                            ),
                            ft.Container(expand=True),
                            pill(badge, fg, bg),
                        ],
                    ),
                    ft.Container(height=8),
                    ft.Text(title, size=14, weight=ft.FontWeight.BOLD),
                    ft.Text(subtitle, size=11, color=TEXT_MUTED, max_lines=1),
                ],
                spacing=2,
            ),
            bgcolor=CARD_BG,
            border_radius=16,
            padding=14,
            border=ft.Border.all(1, BORDER),
            expand=True,
            on_click=on_click,
        )

    # -------------------- GLOBAL SEARCH --------------------
    def open_global_search(_=None):
        q_in = styled_input("Search notes, reminders, docs, PDFs, passwords...")
        res_col = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=260)

        def do_search(_):
            q = (q_in.value or "").strip().lower()
            res_col.controls.clear()
            if not q:
                page.update()
                return
            hits = []
            for n in state["notes"]:
                if q in n.lower():
                    hits.append(("Note", n[:38], 2, 1))
            for r in state["reminders"]:
                if q in r["text"].lower() or q in r["date"].lower():
                    hits.append(("Rem", f"{r['date']} • {r['text']}", 2, 0))
            for d in state["docs"]:
                if q in d["type"].lower():
                    hits.append(("Doc", d["type"], 4, 0))
            for p in state["passwords"]:
                if q in p["site"].lower() or q in p["user"].lower():
                    hits.append(("Pwd", f"{p['site']} • {p['user']}", 4, 1))
            for t in state["tickets"]:
                if q in t["title"].lower() or q in t.get("ref", "").lower():
                    hits.append(("Ticket", t["title"], 4, 2))
            for pdf in state["pdf_links"]:
                if q in pdf["title"].lower() or q in pdf.get("folder", "").lower():
                    hits.append(("PDF", f"{pdf['folder']} / {pdf['title']}", 4, 3))

            if not hits:
                res_col.controls.append(ft.Text("No matches found.", color=TEXT_MUTED, size=12))
            else:
                for kind, txt, tab_i, sub_i in hits:
                    res_col.controls.append(
                        ft.Container(
                            content=ft.Row(
                                [pill(kind, accent(), accent_bg()), ft.Text(txt, size=12, expand=True, max_lines=1)],
                                spacing=8,
                            ),
                            bgcolor=CARD_ALT,
                            border_radius=10,
                            padding=10,
                            on_click=lambda _, ti=tab_i, si=sub_i: (
                                setattr(dlg, "open", False),
                                state.__setitem__("notes_sub" if ti == 2 else "vault_sub", si),
                                switch_tab(ti),
                            ),
                        )
                    )
            page.update()

        q_in.on_change = do_search
        dlg = ft.AlertDialog(
            title=ft.Text("Global Search", weight=ft.FontWeight.BOLD),
            content=ft.Column([q_in, res_col], tight=True, spacing=10, width=330),
            actions=[ft.TextButton("Close", on_click=lambda _: (setattr(dlg, "open", False), page.update()))],
            bgcolor=CARD_BG,
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    # -------------------- SETTINGS --------------------
    def open_settings(_=None):
        name_in = styled_input("Display Name", value=state["user_name"])
        pin_in = styled_input("Set / Change Vault PIN (blank keeps current)", password=True)
        accent_dd = styled_dropdown("Accent Theme", state["accent_name"], list(ACCENT_PALETTES.keys()))
        pic_status = ft.Text(
            os.path.basename(state["profile_pic"]) if state["profile_pic"] else "No picture selected",
            size=11,
            color=TEXT_MUTED,
        )

        def on_pic_picked(path):
            if path:
                state["profile_pic"] = path
                save("profile_pic", path)
                pic_status.value = os.path.basename(path)
                page.update()

        def save_settings(_):
            state["user_name"] = (name_in.value or "").strip() or "User"
            state["accent_name"] = accent_dd.value
            save("user_name", state["user_name"])
            save("accent_name", state["accent_name"])
            if (pin_in.value or "").strip():
                state["vault_pin"] = hash_pin(pin_in.value.strip())
                save("vault_pin", state["vault_pin"])
            apply_theme()
            nav_bar.indicator_color = accent_bg()
            dlg.open = False
            switch_tab(nav_bar.selected_index)
            toast("Theme & settings saved!")

        dlg = ft.AlertDialog(
            title=ft.Text("Customize & Security", weight=ft.FontWeight.BOLD),
            content=ft.Column(
                [
                    name_in,
                    accent_dd,
                    pin_in,
                    ft.Row(
                        [
                            ft.OutlinedButton(
                                "Pick Profile Picture",
                                icon=ft.Icons.PERSON_ADD,
                                on_click=lambda _: pick_file(on_pic_picked, ["png", "jpg", "jpeg", "webp"]),
                            ),
                            pic_status,
                        ],
                        spacing=8,
                    ),
                ],
                tight=True,
                spacing=10,
                width=320,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: (setattr(dlg, "open", False), page.update())),
                ft.Button("Save", bgcolor=accent(), color="white", on_click=save_settings),
            ],
            bgcolor=CARD_BG,
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    # -------------------- 1. AESTHETIC DASHBOARD --------------------
    def build_dashboard():
        inc = sum(t["amount"] for t in state["transactions"] if t["type"] == "Income")
        exp = sum(t["amount"] for t in state["transactions"] if t["type"] == "Expense")
        bal = inc - exp
        now = datetime.datetime.now()
        has_pic = bool(state["profile_pic"] and os.path.exists(state["profile_pic"]))

        hero = ft.Container(
            content=ft.Row(
                [
                    ft.CircleAvatar(
                        foreground_image_src=state["profile_pic"] if has_pic else None,
                        content=None if has_pic else ft.Text(
                            state["user_name"][:1].upper(),
                            size=20,
                            weight=ft.FontWeight.BOLD,
                        ),
                        bgcolor=accent(),
                        color="white",
                        radius=22,
                    ),
                    ft.Column(
                        [
                            ft.Text(f"Hi, {state['user_name']}", size=19, weight=ft.FontWeight.BOLD),
                            ft.Text(now.strftime("%a, %d %b  •  %I:%M %p"), size=11, color=TEXT_MUTED),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.Container(
                        content=ft.IconButton(ft.Icons.SEARCH, icon_size=20, icon_color=TEXT_MUTED, on_click=open_global_search),
                        bgcolor=CARD_ALT,
                        border_radius=12,
                        width=38,
                        height=38,
                    ),
                    ft.Container(
                        content=ft.IconButton(ft.Icons.SETTINGS_OUTLINED, icon_size=20, icon_color=TEXT_MUTED, on_click=open_settings),
                        bgcolor=CARD_ALT,
                        border_radius=12,
                        width=38,
                        height=38,
                    ),
                ],
                spacing=8,
            ),
            padding=ft.Padding.symmetric(horizontal=4, vertical=4),
        )

        balance_card = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text("TOTAL BALANCE", size=10, color=TEXT_MUTED, weight=ft.FontWeight.BOLD),
                                    ft.Text(f"₹{bal:,.2f}", size=28, weight=ft.FontWeight.BOLD),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            ft.Container(
                                content=ft.IconButton(ft.Icons.ADD, icon_color="white", icon_size=22, on_click=lambda _: switch_tab(3)),
                                bgcolor=accent(),
                                border_radius=14,
                                width=42,
                                height=42,
                            ),
                        ],
                    ),
                    ft.Row(
                        [
                            pill(f"▲ ₹{inc:,.0f}", "#4ade80", "#052e16"),
                            pill(f"▼ ₹{exp:,.0f}", "#fb7185", "#4c0519"),
                            ft.Container(expand=True),
                            pill(f"{len(state['notes'])} Notes", accent(), accent_bg()),
                            pill(f"{len(state['docs'])} IDs", "#a78bfa", "#2e1065"),
                        ],
                        spacing=6,
                    ),
                ],
                spacing=12,
            ),
            gradient=ft.LinearGradient(
                begin=ft.Alignment(-1, -1),
                end=ft.Alignment(1, 1),
                colors=["#172554", "#111827"],
            ),
            border_radius=20,
            padding=18,
            border=ft.Border.all(1, accent()),
        )

        bento_r1 = ft.Row(
            [
                bento_tile("Circuit Lab", "Ohm's Law, RC τ, Polar", ft.Icons.MEMORY, "EEE", "cyan", lambda _: (state.__setitem__("tools_sub", 1), switch_tab(1))),
                bento_tile("Secure Vault", "IDs, Pwds, PDFs, Photos", ft.Icons.SHIELD_OUTLINED, f"{len(state['docs'])+len(state['passwords'])+len(state['pdf_links'])}", "violet", lambda _: switch_tab(4)),
            ],
            spacing=10,
        )
        bento_r2 = ft.Row(
            [
                bento_tile("Calculator", "Full scientific keypad", ft.Icons.CALCULATE_OUTLINED, "SCI", "blue", lambda _: (state.__setitem__("tools_sub", 0), switch_tab(1))),
                bento_tile("Calendar", "Dates & reminders", ft.Icons.CALENDAR_MONTH, f"{len(state['reminders'])}", "rose", lambda _: (state.__setitem__("notes_sub", 0), switch_tab(2))),
            ],
            spacing=10,
        )
        bento_r3 = ft.Row(
            [
                bento_tile("PDF Links", "Nested folders & PDFs", ft.Icons.PICTURE_AS_PDF_OUTLINED, f"{len(state['pdf_links'])}", "amber", lambda _: (state.__setitem__("vault_sub", 3), switch_tab(4))),
                bento_tile("Gallery", "Linked photos", ft.Icons.PHOTO_LIBRARY_OUTLINED, f"{len(state['photos'])}", "teal", lambda _: (state.__setitem__("vault_sub", 4), switch_tab(4))),
            ],
            spacing=10,
        )

        rem_items = state["reminders"][:3]
        upcoming_card = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("UPCOMING", size=10, weight=ft.FontWeight.BOLD, color=TEXT_MUTED),
                            ft.Container(expand=True),
                            ft.Text("View all", size=11, color=accent()),
                        ]
                    ),
                    *(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.CIRCLE, size=6, color=accent()),
                                    ft.Text(r["text"], size=12, expand=True, max_lines=1),
                                    ft.Text(r["date"], size=10, color=TEXT_MUTED),
                                ],
                                spacing=8,
                            )
                            for r in rem_items
                        ]
                        if rem_items
                        else [ft.Text("No upcoming reminders. Tap Calendar to add one.", size=12, color=TEXT_MUTED)]
                    ),
                ],
                spacing=6,
            ),
            bgcolor=CARD_BG,
            border_radius=16,
            padding=14,
            border=ft.Border.all(1, BORDER),
            on_click=lambda _: (state.__setitem__("notes_sub", 0), switch_tab(2)),
        )

        return ft.Column(
            [hero, balance_card, bento_r1, bento_r2, bento_r3, upcoming_card],
            spacing=11,
            scroll=ft.ScrollMode.AUTO,
        )

    # -------------------- 2. TOOLS (SCI CALC / CIRCUIT / TIMER / UNITS) --------------------
    def build_tools():
        sub = state["tools_sub"]
        chips = ft.Row(
            [
                ft.Button(
                    lbl,
                    bgcolor=accent() if sub == idx else CARD_BG,
                    color="white" if sub == idx else TEXT_MUTED,
                    height=32,
                    on_click=lambda _, i=idx: (state.__setitem__("tools_sub", i), switch_tab(1)),
                )
                for idx, lbl in enumerate(["Calc", "Circuit", "Timer", "Units"])
            ],
            spacing=6,
            scroll=ft.ScrollMode.AUTO,
        )
        body = ft.Column(spacing=10)

        if sub == 0:  # Scientific Calculator Keypad
            expr_lbl = ft.Text(state["calc_expr"] or "0", size=26, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.RIGHT, max_lines=2)
            hist_lbl = ft.Text(state["calc_history"][0] if state["calc_history"] else "Ready", size=11, color=TEXT_MUTED, text_align=ft.TextAlign.RIGHT)

            def eval_now():
                raw = state["calc_expr"].replace("×", "*").replace("÷", "/").replace("^", "**")
                env = {
                    "__builtins__": {},
                    "sin": lambda x: math.sin(math.radians(x)),
                    "cos": lambda x: math.cos(math.radians(x)),
                    "tan": lambda x: math.tan(math.radians(x)),
                    "sqrt": math.sqrt,
                    "log": math.log10,
                    "ln": math.log,
                    "pi": math.pi,
                    "e": math.e,
                }
                try:
                    res = eval(raw, env)
                    res_str = str(round(res, 8) if isinstance(res, float) else res)
                    state["calc_history"].insert(0, f"{state['calc_expr']} = {res_str}")
                    state["calc_expr"] = res_str
                except Exception:
                    state["calc_expr"] = "Error"
                switch_tab(1)

            def press(tok):
                if tok == "C":
                    state["calc_expr"] = ""
                elif tok == "⌫":
                    state["calc_expr"] = state["calc_expr"][:-1]
                elif tok == "=":
                    eval_now()
                    return
                elif tok in ("sin", "cos", "tan", "log", "ln", "sqrt"):
                    state["calc_expr"] += f"{tok}("
                else:
                    if state["calc_expr"] == "Error":
                        state["calc_expr"] = ""
                    state["calc_expr"] += tok
                expr_lbl.value = state["calc_expr"] or "0"
                page.update()

            rows = [
                ["sin", "cos", "tan", "log", "ln"],
                ["sqrt", "(", ")", "^", "÷"],
                ["7", "8", "9", "C", "⌫"],
                ["4", "5", "6", "×", "-"],
                ["1", "2", "3", "+", "π"],
                ["0", ".", "e", "="],
            ]

            grid = ft.Column(spacing=6)
            for row in rows:
                r_ctrl = []
                for lbl in row:
                    is_eq = lbl == "="
                    is_clr = lbl in ("C", "⌫")
                    is_op = lbl in ("÷", "×", "-", "+", "^")
                    bg = accent() if is_eq else ("#4c0519" if is_clr else (accent_bg() if is_op else CARD_ALT))
                    fg = "white" if is_eq else ("#fb7185" if is_clr else (accent() if is_op else "#f1f5f9"))
                    r_ctrl.append(
                        ft.Container(
                            content=ft.Text(lbl, size=14, weight=ft.FontWeight.BOLD, color=fg),
                            bgcolor=bg,
                            border_radius=12,
                            height=46,
                            alignment=ft.Alignment(0, 0),
                            expand=2 if is_eq else 1,
                            on_click=lambda _, t=lbl: press(t),
                        )
                    )
                grid.controls.append(ft.Row(r_ctrl, spacing=6))

            body.controls.append(
                ft.Container(
                    ft.Column(
                        [
                            ft.Container(
                                ft.Column([hist_lbl, expr_lbl], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=4),
                                bgcolor="#0b1120", border_radius=12, padding=14, width=float("inf"), border=ft.Border.all(1, BORDER),
                            ),
                            grid,
                        ],
                        spacing=10,
                    ),
                    bgcolor=CARD_BG, border_radius=16, padding=12, border=ft.Border.all(1, BORDER),
                )
            )

        elif sub == 1:  # Circuit Toolkit
            v_in = styled_input("V (Volts)", expand=True, keyboard_type=ft.KeyboardType.NUMBER)
            i_in = styled_input("I (Amps)", expand=True, keyboard_type=ft.KeyboardType.NUMBER)
            r_in = styled_input("R (Ohms)", expand=True, keyboard_type=ft.KeyboardType.NUMBER)
            ohm_out = ft.Text("Fill any two values", size=12, color=accent())

            def solve_ohm(_):
                try:
                    v = float(v_in.value) if v_in.value.strip() else None
                    i = float(i_in.value) if i_in.value.strip() else None
                    r = float(r_in.value) if r_in.value.strip() else None
                    if v is not None and i is not None and i != 0:
                        r = v / i
                    elif v is not None and r is not None and r != 0:
                        i = v / r
                    elif i is not None and r is not None:
                        v = i * r
                    else:
                        ohm_out.value = "Enter any 2 non-zero values"
                        page.update()
                        return
                    ohm_out.value = f"V={v:.3f}V | I={i:.3f}A | R={r:.3f}Ω | P={v*i:.3f}W"
                except ValueError:
                    ohm_out.value = "Invalid number"
                page.update()

            rc_r = styled_input("R (Ohms)", expand=True, keyboard_type=ft.KeyboardType.NUMBER)
            rc_c = styled_input("C (µF)", expand=True, keyboard_type=ft.KeyboardType.NUMBER)
            rc_out = ft.Text("τ = R·C, f_c = 1/2πRC", size=12, color=accent())

            def solve_rc(_):
                try:
                    r, c = float(rc_r.value), float(rc_c.value) * 1e-6
                    tau = r * c
                    fc = 1 / (2 * math.pi * tau)
                    rc_out.value = f"τ = {tau*1000:.3f} ms  |  f_c = {fc:.2f} Hz"
                except (ValueError, ZeroDivisionError):
                    rc_out.value = "Invalid input"
                page.update()

            cx_a = styled_input("Real / Mag", expand=True)
            cx_b = styled_input("Imag / Angle (°)", expand=True)
            cx_out = ft.Text("Result: —", size=12, color=accent())

            def to_polar(_):
                try:
                    mag, ang = cmath.polar(complex(float(cx_a.value), float(cx_b.value)))
                    cx_out.value = f"{mag:.4f} ∠ {math.degrees(ang):.2f}°"
                except ValueError:
                    cx_out.value = "Invalid input"
                page.update()

            def to_rect(_):
                try:
                    z = cmath.rect(float(cx_a.value), math.radians(float(cx_b.value)))
                    s = "+" if z.imag >= 0 else "-"
                    cx_out.value = f"{z.real:.4f} {s} j{abs(z.imag):.4f}"
                except ValueError:
                    cx_out.value = "Invalid input"
                page.update()

            body.controls.extend([
                ft.Container(ft.Column([ft.Text("Ohm's Law & Power", weight=ft.FontWeight.BOLD), ft.Row([v_in, i_in, r_in], spacing=6), ft.Button("Solve", bgcolor=accent(), color="white", on_click=solve_ohm), ohm_out], spacing=8), bgcolor=CARD_BG, border_radius=16, padding=14, border=ft.Border.all(1, BORDER)),
                ft.Container(ft.Column([ft.Text("RC Time Constant", weight=ft.FontWeight.BOLD), ft.Row([rc_r, rc_c], spacing=6), ft.Button("Calculate", bgcolor=accent(), color="white", on_click=solve_rc), rc_out], spacing=8), bgcolor=CARD_BG, border_radius=16, padding=14, border=ft.Border.all(1, BORDER)),
                ft.Container(ft.Column([ft.Text("Rect ↔ Polar Converter", weight=ft.FontWeight.BOLD), ft.Row([cx_a, cx_b], spacing=6), ft.Row([ft.Button("Rect → Polar", bgcolor=accent(), color="white", on_click=to_polar, expand=True), ft.OutlinedButton("Polar → Rect", on_click=to_rect, expand=True)], spacing=8), cx_out], spacing=8), bgcolor=CARD_BG, border_radius=16, padding=14, border=ft.Border.all(1, BORDER)),
            ])

        elif sub == 2:  # Stopwatch
            def fmt(s):
                return f"{int(s//3600):02d}:{int((s%3600)//60):02d}:{int(s%60):02d}.{int((s-int(s))*100):02d}"

            def cur_sw():
                return state["sw_elapsed"] + ((time.perf_counter() - state["sw_start"]) if state["sw_running"] else 0.0)

            sw_txt = ft.Text(fmt(cur_sw()), size=34, weight=ft.FontWeight.BOLD, color=accent())

            def sw_toggle(_):
                if not state["sw_running"]:
                    state["sw_running"] = True
                    state["sw_start"] = time.perf_counter()
                else:
                    state["sw_running"] = False
                    state["sw_elapsed"] += time.perf_counter() - state["sw_start"]
                switch_tab(1)

            def sw_lap(_):
                v = cur_sw()
                if v > 0:
                    state["sw_laps"].insert(0, fmt(v))
                    switch_tab(1)

            def sw_reset(_):
                state["sw_running"] = False
                state["sw_elapsed"] = 0.0
                state["sw_laps"] = []
                switch_tab(1)

            body.controls.append(
                ft.Container(
                    ft.Column(
                        [
                            ft.Text(datetime.datetime.now().strftime("%A, %d %b %Y • %I:%M %p"), size=12, color=TEXT_MUTED),
                            sw_txt,
                            ft.Row([ft.Button("Pause" if state["sw_running"] else "Start", bgcolor=accent(), color="white", on_click=sw_toggle, expand=True), ft.OutlinedButton("Lap", on_click=sw_lap, expand=True), ft.OutlinedButton("Reset", on_click=sw_reset, expand=True)], spacing=6),
                            *[ft.Container(ft.Row([ft.Text(f"Lap {len(state['sw_laps'])-i}", size=12), ft.Container(expand=True), ft.Text(lp, size=12, color=accent())]), bgcolor=CARD_ALT, border_radius=8, padding=8) for i, lp in enumerate(state["sw_laps"][:6])],
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10,
                    ),
                    bgcolor=CARD_BG, border_radius=16, padding=18, border=ft.Border.all(1, BORDER),
                )
            )

        else:  # Units
            conv_map = {
                "m → ft": lambda v: v * 3.28084,
                "ft → m": lambda v: v / 3.28084,
                "cm → in": lambda v: v / 2.54,
                "kg → lb": lambda v: v * 2.20462,
                "°C → °F": lambda v: (v * 9 / 5) + 32,
                "°F → °C": lambda v: (v - 32) * 5 / 9,
            }
            dd = styled_dropdown("Conversion", "m → ft", list(conv_map.keys()))
            val_in = styled_input("Enter value", keyboard_type=ft.KeyboardType.NUMBER)
            out_lbl = ft.Text("Result: —", size=18, weight=ft.FontWeight.BOLD, color=accent())

            def do_conv(_):
                try:
                    out_lbl.value = f"Result: {conv_map[dd.value](float(val_in.value)):.4f}"
                except ValueError:
                    out_lbl.value = "Invalid number"
                page.update()

            body.controls.append(
                ft.Container(
                    ft.Column([dd, val_in, ft.Button("Convert", bgcolor=accent(), color="white", on_click=do_conv), out_lbl], spacing=10),
                    bgcolor=CARD_BG, border_radius=16, padding=16, border=ft.Border.all(1, BORDER),
                )
            )

        return ft.Column([ft.Text("Tools", size=22, weight=ft.FontWeight.BOLD), chips, body], spacing=12, scroll=ft.ScrollMode.AUTO)

    # -------------------- 3. CALENDAR + NOTES --------------------
    def build_notes_rem():
        sub = state["notes_sub"]
        chips = ft.Row(
            [
                ft.Button(lbl, bgcolor=accent() if sub == idx else CARD_BG, color="white" if sub == idx else TEXT_MUTED, height=32, on_click=lambda _, i=idx: (state.__setitem__("notes_sub", i), switch_tab(2)))
                for idx, lbl in enumerate(["Calendar", "Notes"])
            ],
            spacing=6,
        )
        body = ft.Column(spacing=10)

        if sub == 0:  # Interactive Calendar
            yr, mo = state["cal_year"], state["cal_month"]
            sel = state["cal_selected"]

            def shift_mo(delta):
                m = state["cal_month"] + delta
                y = state["cal_year"]
                if m == 0:
                    m, y = 12, y - 1
                elif m == 13:
                    m, y = 1, y + 1
                state["cal_month"], state["cal_year"] = m, y
                switch_tab(2)

            header = ft.Row(
                [
                    ft.IconButton(ft.Icons.CHEVRON_LEFT, on_click=lambda _: shift_mo(-1)),
                    ft.Text(f"{calendar.month_name[mo]} {yr}", size=16, weight=ft.FontWeight.BOLD, expand=True, text_align=ft.TextAlign.CENTER),
                    ft.IconButton(ft.Icons.CHEVRON_RIGHT, on_click=lambda _: shift_mo(1)),
                ]
            )
            rem_dates = {r["date"] for r in state["reminders"]}
            grid = ft.Column(spacing=4)
            grid.controls.append(ft.Row([ft.Text(d, size=10, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER, expand=True) for d in ["M", "T", "W", "T", "F", "S", "S"]]))
            for wk in calendar.monthcalendar(yr, mo):
                row_c = []
                for d in wk:
                    if d == 0:
                        row_c.append(ft.Container(expand=True, height=36))
                    else:
                        ds = f"{yr:04d}-{mo:02d}-{d:02d}"
                        is_sel = ds == sel
                        has_r = ds in rem_dates
                        row_c.append(
                            ft.Container(
                                content=ft.Text(f"{d}•" if has_r else str(d), size=12, weight=ft.FontWeight.BOLD if (is_sel or has_r) else ft.FontWeight.NORMAL, color="white" if is_sel else (accent() if has_r else "#e2e8f0")),
                                bgcolor=accent() if is_sel else (accent_bg() if has_r else CARD_ALT),
                                border_radius=8, height=36, alignment=ft.Alignment(0, 0), expand=True,
                                on_click=lambda _, x=ds: (state.__setitem__("cal_selected", x), switch_tab(2)),
                            )
                        )
                grid.controls.append(ft.Row(row_c, spacing=4))

            rem_in = styled_input(f"Add reminder for {sel}", expand=True)

            def add_rem(_):
                txt = (rem_in.value or "").strip()
                if not txt:
                    return
                state["reminders"].insert(0, {"date": sel, "text": txt})
                save("reminders", state["reminders"])
                switch_tab(2)

            day_rems = [(i, r) for i, r in enumerate(state["reminders"]) if r["date"] == sel]
            body.controls.extend([
                ft.Container(ft.Column([header, grid], spacing=6), bgcolor=CARD_BG, border_radius=16, padding=12, border=ft.Border.all(1, BORDER)),
                ft.Row([rem_in, ft.IconButton(ft.Icons.ADD_CIRCLE, icon_color=accent(), icon_size=34, on_click=add_rem)]),
                ft.Text(f"REMINDERS — {sel}", size=11, weight=ft.FontWeight.BOLD, color=TEXT_MUTED),
                *([
                    ft.Container(
                        ft.Row([ft.Text(r["text"], size=13, expand=True), ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, idx=i: (state["reminders"].pop(idx), save("reminders", state["reminders"]), switch_tab(2)))]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=12, vertical=6), border=ft.Border.all(1, BORDER),
                    )
                    for i, r in day_rems
                ] or [ft.Text("No reminders for this date.", size=12, color=TEXT_MUTED)]),
            ])

        else:  # Notes
            note_in = styled_input("Quick note...", expand=True)

            def add_note(_):
                txt = (note_in.value or "").strip()
                if not txt:
                    return
                state["notes"].insert(0, txt)
                save("notes", state["notes"])
                switch_tab(2)

            body.controls.append(ft.Row([note_in, ft.IconButton(ft.Icons.ADD_CIRCLE, icon_color=accent(), icon_size=34, on_click=add_note)]))
            for idx, n in enumerate(state["notes"]):
                body.controls.append(
                    ft.Container(
                        ft.Row([ft.Text(n, size=13, expand=True), ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, i=idx: (state["notes"].pop(i), save("notes", state["notes"]), switch_tab(2)))]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=12, vertical=8), border=ft.Border.all(1, BORDER),
                    )
                )

        return ft.Column([ft.Text("Calendar & Notes", size=22, weight=ft.FontWeight.BOLD), chips, body], spacing=10, scroll=ft.ScrollMode.AUTO)

    # -------------------- 4. MONEY MANAGER --------------------
    def build_money():
        tx_type = styled_dropdown("Type", "Expense", ["Expense", "Income"], width=118)
        tx_cat = styled_input("Category (Food, Parts...)", expand=True)
        tx_amt = styled_input("₹ Amount", width=120, keyboard_type=ft.KeyboardType.NUMBER)

        def add_tx(_):
            try:
                amt = float(tx_amt.value.strip())
            except ValueError:
                toast("Enter a valid amount")
                return
            state["transactions"].insert(0, {"date": datetime.date.today().isoformat(), "type": tx_type.value, "category": tx_cat.value.strip() or "General", "amount": amt})
            save("transactions", state["transactions"])
            switch_tab(3)

        inc = sum(t["amount"] for t in state["transactions"] if t["type"] == "Income")
        exp = sum(t["amount"] for t in state["transactions"] if t["type"] == "Expense")
        by_cat = {}
        for t in state["transactions"]:
            if t["type"] == "Expense":
                by_cat[t["category"]] = by_cat.get(t["category"], 0) + t["amount"]

        cat_bars = [
            ft.Column([ft.Row([ft.Text(cat, size=11), ft.Container(expand=True), ft.Text(f"₹{amt:,.0f} ({amt/max(exp,1)*100:.0f}%)", size=11, color=TEXT_MUTED)]), ft.ProgressBar(value=amt / max(exp, 1), color=accent(), bgcolor=CARD_ALT)], spacing=3)
            for cat, amt in sorted(by_cat.items(), key=lambda x: x[1], reverse=True)[:5]
        ]

        return ft.Column(
            [
                ft.Text("Money Manager", size=22, weight=ft.FontWeight.BOLD),
                ft.Container(
                    ft.Row([
                        ft.Column([ft.Text("Income", size=11, color=TEXT_MUTED), ft.Text(f"₹{inc:,.0f}", color="#4ade80", weight=ft.FontWeight.BOLD, size=16)]),
                        ft.Column([ft.Text("Expense", size=11, color=TEXT_MUTED), ft.Text(f"₹{exp:,.0f}", color="#fb7185", weight=ft.FontWeight.BOLD, size=16)]),
                        ft.Column([ft.Text("Balance", size=11, color=TEXT_MUTED), ft.Text(f"₹{inc-exp:,.0f}", weight=ft.FontWeight.BOLD, size=16)]),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    bgcolor=CARD_BG, border_radius=16, padding=14, border=ft.Border.all(1, BORDER),
                ),
                ft.Row([tx_type, tx_cat], spacing=6),
                ft.Row([tx_amt, ft.Button("Add Entry", bgcolor=accent(), color="white", on_click=add_tx, expand=True)], spacing=8),
                *([ft.Container(ft.Column([ft.Text("Spending Breakdown", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED), *cat_bars], spacing=8), bgcolor=CARD_BG, border_radius=16, padding=14, border=ft.Border.all(1, BORDER))] if cat_bars else []),
                *[
                    ft.Container(
                        ft.Row([
                            ft.Column([ft.Text(t["category"], size=13, weight=ft.FontWeight.BOLD), ft.Text(t["date"], size=11, color=TEXT_MUTED)], expand=True, spacing=1),
                            ft.Text(f"{'+' if t['type']=='Income' else '-'}₹{t['amount']:,.2f}", color="#4ade80" if t["type"] == "Income" else "#fb7185", weight=ft.FontWeight.BOLD),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, i=idx: (state["transactions"].pop(i), save("transactions", state["transactions"]), switch_tab(3))),
                        ]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=12, vertical=6), border=ft.Border.all(1, BORDER),
                    )
                    for idx, t in enumerate(state["transactions"])
                ],
            ],
            spacing=10, scroll=ft.ScrollMode.AUTO,
        )

    # -------------------- 5. SECURE VAULT (IDs / PASSWORDS / TICKETS / NESTED PDFs / PHOTOS) --------------------
    def build_vault():
        if state["vault_pin"] and not state["vault_unlocked"]:
            pin_in = styled_input("Enter Vault PIN", password=True, can_reveal_password=True)

            def unlock(_):
                if hash_pin(pin_in.value) == state["vault_pin"]:
                    state["vault_unlocked"] = True
                    switch_tab(4)
                else:
                    toast("Incorrect PIN")

            return ft.Column(
                [ft.Container(height=70), ft.Icon(ft.Icons.SHIELD, size=60, color=accent()), ft.Text("Secure Vault Locked", size=20, weight=ft.FontWeight.BOLD), pin_in, ft.Button("Unlock Vault", bgcolor=accent(), color="white", on_click=unlock)],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12,
            )

        sub = state["vault_sub"]
        chips = ft.Row(
            [
                ft.Button(lbl, bgcolor=accent() if sub == idx else CARD_BG, color="white" if sub == idx else TEXT_MUTED, height=32, on_click=lambda _, i=idx: (state.__setitem__("vault_sub", i), switch_tab(4)))
                for idx, lbl in enumerate(["IDs", "Passwords", "Tickets", "PDFs", "Photos"])
            ],
            spacing=6, scroll=ft.ScrollMode.AUTO,
        )
        body = ft.Column(spacing=8)

        if sub == 0:  # IDs, Custom IDs & Photocopy/PDF Attachment
            doc_type = styled_dropdown(
                "Document Type",
                "Aadhaar Card",
                [
                    "Aadhaar Card",
                    "PAN Card",
                    "Voter ID",
                    "Class 10 Marksheet",
                    "Class 12 Marksheet",
                    "ATM / Debit Card",
                    "Credit Card",
                    "Passport",
                    "Custom ID...",
                ],
            )
            custom_name = styled_input("Custom ID Name", visible=False)
            doc_num = styled_input("Number / Roll No", expand=True)
            picked_doc = {"path": ""}
            doc_file_lbl = ft.Text("No scan attached", size=11, color=TEXT_MUTED)

            def on_type_change(_):
                custom_name.visible = doc_type.value == "Custom ID..."
                page.update()

            doc_type.on_change = on_type_change

            def on_doc_file(path):
                if path:
                    picked_doc["path"] = path
                    doc_file_lbl.value = os.path.basename(path)
                    page.update()

            def add_doc(_):
                if not (doc_num.value or "").strip():
                    return
                final_type = (custom_name.value or "").strip() if doc_type.value == "Custom ID..." else doc_type.value
                if not final_type:
                    toast("Enter a custom ID name")
                    return
                state["docs"].insert(
                    0,
                    {
                        "type": final_type,
                        "number": doc_num.value.strip(),
                        "file": picked_doc["path"],
                    },
                )
                save("docs", state["docs"])
                switch_tab(4)

            body.controls.extend([
                doc_type,
                custom_name,
                ft.Row([doc_num, ft.Button("Save", bgcolor=accent(), color="white", on_click=add_doc)], spacing=6),
                ft.Row(
                    [
                        ft.OutlinedButton(
                            "Attach Scan / PDF",
                            icon=ft.Icons.UPLOAD_FILE,
                            on_click=lambda _: pick_file(on_doc_file, ["pdf", "png", "jpg", "jpeg", "webp"]),
                        ),
                        doc_file_lbl,
                    ],
                    spacing=8,
                ),
                ft.TextButton(
                    "Hide Numbers" if state["reveal_docs"] else "Show Numbers",
                    on_click=lambda _: (state.__setitem__("reveal_docs", not state["reveal_docs"]), switch_tab(4)),
                ),
            ])
            for idx, d in enumerate(state["docs"]):
                raw = d["number"]
                shown = raw if state["reveal_docs"] else ("•" * max(4, len(raw) - 4)) + raw[-4:]
                actions = [
                    ft.IconButton(
                        ft.Icons.DELETE_OUTLINE,
                        icon_color="#fb7185",
                        on_click=lambda _, i=idx: (state["docs"].pop(i), save("docs", state["docs"]), switch_tab(4)),
                    )
                ]
                if d.get("file"):
                    actions.insert(
                        0,
                        ft.IconButton(
                            ft.Icons.OPEN_IN_NEW,
                            icon_color=accent(),
                            on_click=lambda _, p=d["file"]: open_path_or_url(p),
                        ),
                    )
                body.controls.append(
                    ft.Container(
                        ft.Row(
                            [
                                ft.Column(
                                    [
                                        ft.Text(d["type"], size=13, weight=ft.FontWeight.BOLD),
                                        ft.Text(shown, size=12, color=accent()),
                                    ],
                                    expand=True,
                                ),
                                *actions,
                            ]
                        ),
                        bgcolor=CARD_BG,
                        border_radius=12,
                        padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                        border=ft.Border.all(1, BORDER),
                    )
                )

        elif sub == 1:  # Passwords
            p_site = styled_input("Site / App")
            p_user = styled_input("Username / Email")
            p_pass = styled_input("Password", password=True, can_reveal_password=True)

            def add_pwd(_):
                if not (p_site.value and p_pass.value):
                    return
                state["passwords"].insert(0, {"site": p_site.value.strip(), "user": p_user.value.strip(), "password": p_pass.value.strip()})
                save("passwords", state["passwords"])
                switch_tab(4)

            body.controls.extend([
                p_site,
                p_user,
                p_pass,
                ft.Row([
                    ft.Button("Save Password", bgcolor=accent(), color="white", on_click=add_pwd, expand=True),
                    ft.TextButton("Hide" if state["reveal_pwds"] else "Show", on_click=lambda _: (state.__setitem__("reveal_pwds", not state["reveal_pwds"]), switch_tab(4))),
                ]),
            ])
            for idx, p in enumerate(state["passwords"]):
                shown = p["password"] if state["reveal_pwds"] else "••••••••••"
                body.controls.append(
                    ft.Container(
                        ft.Row([
                            ft.Column([ft.Text(f"{p['site']} • {p['user']}", size=13, weight=ft.FontWeight.BOLD), ft.Text(shown, size=12, color=accent())], expand=True),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, i=idx: (state["passwords"].pop(i), save("passwords", state["passwords"]), switch_tab(4))),
                        ]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=12, vertical=6), border=ft.Border.all(1, BORDER),
                    )
                )

        elif sub == 2:  # Tickets (Auto-adds to Calendar Reminders)
            t_type = styled_dropdown("Type", "Train", ["Train", "Flight", "Bus", "Event", "Movie"], width=110)
            t_title = styled_input("Title / Route", expand=True)
            t_ref = styled_input("PNR / Ref", expand=True)
            t_date = styled_input("Date (YYYY-MM-DD)", value=today.isoformat(), width=140)

            def add_tkt(_):
                title = (t_title.value or "").strip()
                if not title:
                    toast("Enter a ticket title or route")
                    return
                t_ref_val = (t_ref.value or "").strip() or "—"
                t_date_val = (t_date.value or "").strip() or today.isoformat()
                rem_text = f"[{t_type.value} Ticket] {title} (Ref: {t_ref_val})"

                state["tickets"].insert(
                    0,
                    {
                        "type": t_type.value,
                        "title": title,
                        "ref": t_ref_val,
                        "date": t_date_val,
                    },
                )
                # Auto-add matching reminder to Calendar
                state["reminders"].insert(
                    0,
                    {
                        "date": t_date_val,
                        "text": rem_text,
                        "source": "ticket",
                    },
                )
                save("tickets", state["tickets"])
                save("reminders", state["reminders"])
                switch_tab(4)
                toast(f"Ticket saved & reminder added for {t_date_val}!")

            def del_tkt(idx):
                t = state["tickets"].pop(idx)
                rem_text = f"[{t['type']} Ticket] {t['title']} (Ref: {t['ref']})"
                state["reminders"] = [
                    r for r in state["reminders"]
                    if not (r.get("date") == t.get("date") and r.get("text") == rem_text)
                ]
                save("tickets", state["tickets"])
                save("reminders", state["reminders"])
                switch_tab(4)

            body.controls.extend([
                ft.Row([t_type, t_title], spacing=6),
                ft.Row([t_ref, t_date], spacing=6),
                ft.Button("Save Ticket & Add Reminder", icon=ft.Icons.CONFIRMATION_NUMBER, bgcolor=accent(), color="white", on_click=add_tkt),
            ])
            for idx, t in enumerate(state["tickets"]):
                body.controls.append(
                    ft.Container(
                        ft.Row([
                            ft.Column([ft.Text(f"[{t['type']}] {t['title']}", size=13, weight=ft.FontWeight.BOLD), ft.Text(f"{t['date']} • Ref: {t['ref']}", size=11, color=accent())], expand=True),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, i=idx: del_tkt(i)),
                        ]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=12, vertical=6), border=ft.Border.all(1, BORDER),
                    )
                )

        elif sub == 3:  # Nested Folder Explorer for PDFs
            cwd = state["pdf_cwd"]

            def child_folders_of(parent):
                prefix = parent + "/"
                found = set()
                for fp in state["pdf_folders"]:
                    if fp.startswith(prefix):
                        rest = fp[len(prefix):]
                        next_name = rest.split("/", 1)[0]
                        if next_name:
                            found.add(f"{parent}/{next_name}")
                return sorted(found, key=lambda x: x.lower())

            def pdfs_in(parent):
                items = [(i, p) for i, p in enumerate(state["pdf_links"]) if p.get("folder", "Root") == parent]
                return sorted(items, key=lambda pair: pair[1]["title"].lower())

            def go_to(path):
                state["pdf_cwd"] = path
                switch_tab(4)

            def go_up(_=None):
                if cwd != "Root":
                    state["pdf_cwd"] = cwd.rsplit("/", 1)[0]
                    switch_tab(4)

            parts = cwd.split("/")
            crumb_controls = []
            for idx_p, part in enumerate(parts):
                target = "/".join(parts[: idx_p + 1])
                crumb_controls.append(
                    ft.TextButton(
                        part,
                        on_click=lambda _, t=target: go_to(t),
                        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=4, vertical=0)),
                    )
                )
                if idx_p < len(parts) - 1:
                    crumb_controls.append(ft.Text("/", color=TEXT_MUTED, size=12))

            nav_row = ft.Row(
                [
                    ft.IconButton(
                        ft.Icons.ARROW_BACK,
                        icon_size=18,
                        disabled=(cwd == "Root"),
                        on_click=go_up,
                    ),
                    ft.Row(crumb_controls, spacing=0, scroll=ft.ScrollMode.AUTO, expand=True),
                ],
                spacing=2,
            )

            new_folder_in = styled_input("New subfolder name...", expand=True)

            def create_folder(_):
                name = (new_folder_in.value or "").strip().replace("/", "-")
                if not name:
                    toast("Enter a folder name")
                    return
                full_path = f"{cwd}/{name}"
                if full_path in state["pdf_folders"]:
                    toast("Folder already exists here")
                    return
                state["pdf_folders"].append(full_path)
                save("pdf_folders", state["pdf_folders"])
                switch_tab(4)

            def delete_folder(fp):
                prefix = fp + "/"
                state["pdf_folders"] = [f for f in state["pdf_folders"] if f != fp and not f.startswith(prefix)]
                state["pdf_links"] = [p for p in state["pdf_links"] if p.get("folder", "Root") != fp and not p.get("folder", "Root").startswith(prefix)]
                save("pdf_folders", state["pdf_folders"])
                save("pdf_links", state["pdf_links"])
                switch_tab(4)

            pdf_title = styled_input("PDF Title", expand=True)
            pdf_path = styled_input("Picked PDF path or paste URL", expand=True)

            def on_pdf_picked(path):
                if path:
                    pdf_path.value = path
                    if not (pdf_title.value or "").strip():
                        pdf_title.value = os.path.splitext(os.path.basename(path))[0]
                    page.update()

            def add_pdf(_):
                if not ((pdf_title.value or "").strip() and (pdf_path.value or "").strip()):
                    toast("Pick a PDF or enter a title & path")
                    return
                state["pdf_links"].append(
                    {
                        "folder": cwd,
                        "title": pdf_title.value.strip(),
                        "path": pdf_path.value.strip(),
                    }
                )
                save("pdf_links", state["pdf_links"])
                switch_tab(4)

            body.controls.extend([
                nav_row,
                ft.Row(
                    [
                        new_folder_in,
                        ft.Button("New Folder", icon=ft.Icons.CREATE_NEW_FOLDER, bgcolor=CARD_ALT, color=accent(), on_click=create_folder),
                    ],
                    spacing=6,
                ),
                ft.Container(
                    ft.Column(
                        [
                            pdf_title,
                            ft.Row(
                                [
                                    pdf_path,
                                    ft.IconButton(
                                        ft.Icons.FOLDER_OPEN,
                                        icon_color=accent(),
                                        tooltip="Browse PDF",
                                        on_click=lambda _: pick_file(on_pdf_picked, ["pdf"]),
                                    ),
                                ],
                                spacing=4,
                            ),
                            ft.Button(
                                f"Add PDF to '{parts[-1]}'",
                                icon=ft.Icons.LINK,
                                bgcolor=accent(),
                                color="white",
                                on_click=add_pdf,
                            ),
                        ],
                        spacing=8,
                    ),
                    bgcolor=CARD_BG,
                    border_radius=12,
                    padding=10,
                    border=ft.Border.all(1, BORDER),
                ),
            ])

            subfolders = child_folders_of(cwd)
            for fp in subfolders:
                fname = fp.rsplit("/", 1)[-1]
                f_count = sum(1 for p in state["pdf_links"] if p.get("folder", "Root") == fp or p.get("folder", "Root").startswith(fp + "/"))
                body.controls.append(
                    ft.Container(
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.FOLDER, color="#60a5fa", size=24),
                                ft.Column(
                                    [
                                        ft.Text(fname, size=13, weight=ft.FontWeight.BOLD),
                                        ft.Text(f"{f_count} PDF(s) inside", size=10, color=TEXT_MUTED),
                                    ],
                                    expand=True,
                                    spacing=1,
                                ),
                                ft.IconButton(
                                    ft.Icons.DELETE_OUTLINE,
                                    icon_color="#fb7185",
                                    tooltip="Delete folder & contents",
                                    on_click=lambda _, path=fp: delete_folder(path),
                                ),
                            ]
                        ),
                        bgcolor=CARD_ALT,
                        border_radius=12,
                        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                        border=ft.Border.all(1, BORDER),
                        on_click=lambda _, path=fp: go_to(path),
                    )
                )

            folder_pdfs = pdfs_in(cwd)
            for orig_idx, p in folder_pdfs:
                body.controls.append(
                    ft.Container(
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.PICTURE_AS_PDF, color="#fbbf24"),
                                ft.Column(
                                    [
                                        ft.Text(p["title"], size=13, weight=ft.FontWeight.BOLD),
                                        ft.Text(p["path"], size=10, color=TEXT_MUTED, max_lines=1),
                                    ],
                                    expand=True,
                                    spacing=1,
                                ),
                                ft.IconButton(
                                    ft.Icons.OPEN_IN_NEW,
                                    icon_color=accent(),
                                    on_click=lambda _, path=p["path"]: open_path_or_url(path),
                                ),
                                ft.IconButton(
                                    ft.Icons.DELETE_OUTLINE,
                                    icon_color="#fb7185",
                                    on_click=lambda _, i=orig_idx: (state["pdf_links"].pop(i), save("pdf_links", state["pdf_links"]), switch_tab(4)),
                                ),
                            ]
                        ),
                        bgcolor=CARD_BG,
                        border_radius=12,
                        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                        border=ft.Border.all(1, BORDER),
                    )
                )

            if not subfolders and not folder_pdfs:
                body.controls.append(
                    ft.Text("This folder is empty. Create a subfolder or add a PDF above.", size=12, color=TEXT_MUTED)
                )

        else:  # Photos / Gallery
            ph_title = styled_input("Photo Title")
            ph_path = styled_input("Picked image path or URL", expand=True)

            def on_ph_picked(path):
                if path:
                    ph_path.value = path
                    if not (ph_title.value or "").strip():
                        ph_title.value = os.path.splitext(os.path.basename(path))[0]
                    page.update()

            def add_ph(_):
                if not (ph_path.value or "").strip():
                    return
                state["photos"].insert(0, {"title": (ph_title.value or "Photo").strip(), "path": ph_path.value.strip()})
                save("photos", state["photos"])
                switch_tab(4)

            body.controls.extend([
                ph_title,
                ft.Row(
                    [
                        ph_path,
                        ft.IconButton(
                            ft.Icons.FOLDER_OPEN,
                            icon_color=accent(),
                            tooltip="Browse Photo",
                            on_click=lambda _: pick_file(on_ph_picked, ["png", "jpg", "jpeg", "webp"]),
                        ),
                    ],
                    spacing=4,
                ),
                ft.Button("Add Photo Link", icon=ft.Icons.ADD_PHOTO_ALTERNATE, bgcolor=accent(), color="white", on_click=add_ph),
            ])
            for idx, ph in enumerate(state["photos"]):
                body.controls.append(
                    ft.Container(
                        ft.Row([
                            ft.Icon(ft.Icons.IMAGE, color="#2dd4bf"),
                            ft.Column([ft.Text(ph["title"], size=13, weight=ft.FontWeight.BOLD), ft.Text(ph["path"], size=10, color=TEXT_MUTED, max_lines=1)], expand=True, spacing=1),
                            ft.IconButton(ft.Icons.OPEN_IN_NEW, icon_color=accent(), on_click=lambda _, path=ph["path"]: open_path_or_url(path)),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color="#fb7185", on_click=lambda _, i=idx: (state["photos"].pop(i), save("photos", state["photos"]), switch_tab(4))),
                        ]),
                        bgcolor=CARD_BG, border_radius=12, padding=ft.Padding.symmetric(horizontal=10, vertical=6), border=ft.Border.all(1, BORDER),
                    )
                )

        return ft.Column(
            [
                ft.Row([ft.Text("Secure Vault", size=22, weight=ft.FontWeight.BOLD, expand=True), ft.IconButton(ft.Icons.LOCK_OUTLINE, on_click=lambda _: (state.__setitem__("vault_unlocked", False), switch_tab(4)), visible=bool(state["vault_pin"]))]),
                chips, body,
            ],
            spacing=10, scroll=ft.ScrollMode.AUTO,
        )

    # -------------------- NAVIGATION --------------------
    builders = [build_dashboard, build_tools, build_notes_rem, build_money, build_vault]

    def switch_tab(idx):
        nav_bar.selected_index = idx
        content_area.content = builders[idx]()
        page.update()

    nav_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor="#0d1320",
        indicator_color=accent_bg(),
        on_change=lambda e: switch_tab(e.control.selected_index),
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.GRID_VIEW_OUTLINED, selected_icon=ft.Icons.GRID_VIEW_ROUNDED, label="Home"),
            ft.NavigationBarDestination(icon=ft.Icons.TUNE_OUTLINED, selected_icon=ft.Icons.TUNE, label="Tools"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH_OUTLINED, selected_icon=ft.Icons.CALENDAR_MONTH, label="Calendar"),
            ft.NavigationBarDestination(icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, selected_icon=ft.Icons.ACCOUNT_BALANCE_WALLET, label="Money"),
            ft.NavigationBarDestination(icon=ft.Icons.SHIELD_OUTLINED, selected_icon=ft.Icons.SHIELD, label="Vault"),
        ],
    )

    page.add(content_area, nav_bar)
    switch_tab(0)


ft.run(main)
