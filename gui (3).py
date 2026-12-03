import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from tkinter import font as tkfont
import psycopg2
from psycopg2 import IntegrityError
import bcrypt
import math
import random
import time
from datetime import datetime

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "user1",
    "password": "12345678"
}

BG_COLOR = "#14161a"
SURFACE_COLOR = "#1b1e24"
SURFACE_ALT = "#22262e"
FG_COLOR = "#d6dae1"
MUTED_FG = "#8b93a1"
BTN_BG = "#232830"
BTN_FG = "#dfe3ea"
BTN_HOVER = "#2d343e"
BORDER_COLOR = "#353d49"
ENTRY_BG = "#1d2127"
ENTRY_FG = "#d6dae1"
TREE_BG = "#191c22"
ACCENT_COLOR = "#4f7fb8"
ACCENT_HOVER = "#5b8fcb"
DANGER_COLOR = "#bf6a6a"
SUCCESS_COLOR = "#5f9e6b"
WARNING_COLOR = "#c9a15a"

GAME_COLORS = {
    "clicker": "#5b8fcb",
    "guessnumber": "#8f7cc9",
    "tictactoe": "#c9a15a",
}
GAME_LABELS = {
    "clicker": "Кликер",
    "guessnumber": "Угадай число",
    "tictactoe": "Крестики-нолики",
}
GAME_ORDER = ("clicker", "guessnumber", "tictactoe")
GAME_BY_LABEL = {label: key for key, label in GAME_LABELS.items()}

ROLE_LABELS = {
    "admin": "Администратор",
    "mod": "Модератор",
    "user": "Игрок",
}

RESULT_LABELS = {
    "win": "Победа",
    "loss": "Поражение",
    "draw": "Ничья",
}


def get_connection():
    try:
        return psycopg2.connect(**DB_CONFIG, application_name="gs_app",
                                keepalives=1, keepalives_idle=30,
                                keepalives_interval=10, keepalives_count=3)
    except psycopg2.Error as e:
        messagebox.showerror("Ошибка БД", f"Не удалось подключиться:\n{e}")
        return None


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def check_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))


def _widget_bg(widget):
    try:
        return widget.cget("bg")
    except tk.TclError:
        return BG_COLOR


def _rounded_points(x1, y1, x2, y2, radius, steps=10):
    radius = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = []
    corners = [
        (x1 + radius, y1 + radius, 180, 270),
        (x2 - radius, y1 + radius, 270, 360),
        (x2 - radius, y2 - radius, 0, 90),
        (x1 + radius, y2 - radius, 90, 180),
    ]
    for cx, cy, start, end in corners:
        for step in range(steps + 1):
            angle = math.radians(start + (end - start) * step / steps)
            points.append(cx + radius * math.cos(angle))
            points.append(cy + radius * math.sin(angle))
    return points


def draw_game_donut(canvas, game_counts, surface=SURFACE_COLOR):
    canvas.delete("all")
    size = 190
    pad = 12
    total = sum(game_counts.values())

    if total <= 0:
        canvas.create_text(size / 2, size / 2, text="Нет матчей",
                           fill=MUTED_FG, font=("Arial", 11))
        return

    start = 90.0
    for game in GAME_ORDER:
        count = game_counts.get(game, 0)
        if count <= 0:
            continue
        extent = -359.9 * count / total
        canvas.create_arc(pad, pad, size - pad, size - pad,
                          start=start, extent=extent,
                          fill=GAME_COLORS[game], outline=surface, width=2)
        start += extent

    hole = 52
    canvas.create_oval(hole, hole, size - hole, size - hole,
                       fill=surface, outline=surface)
    canvas.create_text(size / 2, size / 2 - 9, text=str(total),
                       fill=FG_COLOR, font=("Arial", 22, "bold"))
    canvas.create_text(size / 2, size / 2 + 14, text="матчей",
                       fill=MUTED_FG, font=("Arial", 10))


def draw_winrate_gauge(canvas, winrate, total, color, surface=SURFACE_COLOR):
    canvas.delete("all")
    size = 180
    pad = 24
    thickness = 14
    box = (pad, pad, size - pad, size - pad)

    canvas.create_arc(*box, start=90, extent=-359.9, style=tk.ARC,
                      outline=SURFACE_ALT, width=thickness)
    if total > 0:
        extent = -359.9 * max(0.0, min(winrate, 100.0)) / 100.0
        if extent <= -0.1:
            canvas.create_arc(*box, start=90, extent=extent, style=tk.ARC,
                              outline=color, width=thickness)

    canvas.create_text(size / 2, size / 2 - 10,
                       text=f"{winrate:.0f}%" if total else "—",
                       fill=color if total else MUTED_FG,
                       font=("Arial", 24, "bold"))
    canvas.create_text(size / 2, size / 2 + 16, text="winrate",
                       fill=MUTED_FG, font=("Arial", 10))


class RoundedButton(tk.Canvas):

    def __init__(self, parent, text="", command=None, width=20, height=1,
                 font=("Arial", 11), radius=8, state=tk.NORMAL, **kwargs):
        self._parent_bg = kwargs.pop("parent_bg", None) or _widget_bg(parent)
        self._font = tkfont.Font(font=font)
        self._width_chars = width
        self._height_chars = height
        self._radius = radius
        self._text = text
        self._command = command
        self._state = state
        self._hover = False
        self._pressed = False
        self._pad_x = 18
        self._pad_y = 7

        w, h = self._measure()
        super().__init__(parent, width=w, height=h, bg=self._parent_bg,
                         highlightthickness=0, bd=0, cursor="hand2", **kwargs)

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", self._on_configure)
        self._redraw()

    def _measure(self):
        char_width = self._font.measure("0") or 7
        line_height = self._font.metrics("linespace") or 16
        w = char_width * max(self._width_chars, 1) + self._pad_x * 2
        h = line_height * max(self._height_chars, 1) + self._pad_y * 2
        return w, h

    def _on_configure(self, event):
        if event.width > 1 and event.height > 1:
            self._redraw()

    def _redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1:
            w = int(self["width"])
        if h <= 1:
            h = int(self["height"])

        disabled = self._state == tk.DISABLED
        if disabled:
            fill, outline, text_color = SURFACE_COLOR, "#2a3039", "#aab2be"
        elif self._pressed:
            fill, outline, text_color = ACCENT_COLOR, ACCENT_HOVER, "#ffffff"
        elif self._hover:
            fill, outline, text_color = BTN_HOVER, ACCENT_COLOR, "#ffffff"
        else:
            fill, outline, text_color = BTN_BG, BORDER_COLOR, BTN_FG

        points = _rounded_points(1, 1, w - 1, h - 1, self._radius - 1)
        self.create_polygon(points, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text,
                         fill=text_color, font=self._font)

    def _on_enter(self, _event):
        if self._state == tk.NORMAL:
            self._hover = True
            self._redraw()

    def _on_leave(self, _event):
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _event):
        if self._state == tk.NORMAL:
            self._pressed = True
            self._redraw()

    def _on_release(self, event):
        if self._state != tk.NORMAL:
            return
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        w = self.winfo_width() or int(self["width"])
        h = self.winfo_height() or int(self["height"])
        inside = 0 <= event.x <= w and 0 <= event.y <= h
        if was_pressed and inside and callable(self._command):
            self._command()

    def configure(self, **kwargs):
        redraw = False
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            redraw = True
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            redraw = True
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if "font" in kwargs:
            self._font = tkfont.Font(font=kwargs.pop("font"))
            redraw = True
        if "width" in kwargs:
            self._width_chars = kwargs.pop("width")
            redraw = True
        if "height" in kwargs:
            self._height_chars = kwargs.pop("height")
            redraw = True
        if kwargs:
            super().configure(**kwargs)
        if redraw:
            w, h = self._measure()
            super().configure(width=w, height=h)
            self._redraw()

    config = configure

    def __getitem__(self, key):
        if key == "state":
            return self._state
        if key == "text":
            return self._text
        return super().__getitem__(key)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Game System")
        self.root.geometry("900x600")
        self.root.configure(bg=BG_COLOR)

        self._configure_styles()

        self.conn = get_connection()
        if not self.conn:
            root.destroy()
            return

        self.current_user = None

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.cleanup_stale_sessions()
        self.show_auth_frame()

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=BG_COLOR, foreground=FG_COLOR,
                        fieldbackground=ENTRY_BG, bordercolor=BORDER_COLOR,
                        lightcolor=BORDER_COLOR, darkcolor=BORDER_COLOR,
                        troughcolor=BG_COLOR, focuscolor=ACCENT_COLOR)
        style.configure("TFrame", background=BG_COLOR)
        style.configure("TLabel", background=BG_COLOR, foreground=FG_COLOR)
        style.configure("TButton", background=BTN_BG, foreground=BTN_FG,
                        bordercolor=BORDER_COLOR, lightcolor=BTN_BG,
                        darkcolor=BTN_BG, padding=(12, 6), relief="flat")
        style.map("TButton",
                  background=[("active", BTN_HOVER), ("pressed", ACCENT_COLOR)],
                  foreground=[("active", "#ffffff")],
                  bordercolor=[("focus", ACCENT_COLOR)])

        style.configure("TEntry", fieldbackground=ENTRY_BG, foreground=ENTRY_FG,
                        insertcolor=FG_COLOR, bordercolor=BORDER_COLOR,
                        lightcolor=ENTRY_BG, darkcolor=ENTRY_BG, padding=6)
        style.map("TEntry",
                  bordercolor=[("focus", ACCENT_COLOR)],
                  fieldbackground=[("disabled", SURFACE_COLOR)],
                  foreground=[("disabled", MUTED_FG)])

        style.configure("TCombobox",
                        fieldbackground=ENTRY_BG, background=BTN_BG,
                        foreground=ENTRY_FG, arrowcolor=FG_COLOR,
                        bordercolor=BORDER_COLOR, lightcolor=BTN_BG,
                        darkcolor=BTN_BG, padding=6)
        style.map("TCombobox",
                  fieldbackground=[("readonly", ENTRY_BG), ("disabled", SURFACE_COLOR)],
                  foreground=[("readonly", ENTRY_FG), ("disabled", MUTED_FG)],
                  background=[("active", BTN_HOVER)],
                  arrowcolor=[("active", ACCENT_HOVER)],
                  bordercolor=[("focus", ACCENT_COLOR)],
                  selectbackground=[("readonly", ENTRY_BG)],
                  selectforeground=[("readonly", ENTRY_FG)])
        self.root.option_add("*TCombobox*Listbox.background", ENTRY_BG)
        self.root.option_add("*TCombobox*Listbox.foreground", FG_COLOR)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_COLOR)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox.borderWidth", 0)

        style.configure("Treeview",
                        background=TREE_BG, fieldbackground=TREE_BG,
                        foreground=FG_COLOR, bordercolor=BORDER_COLOR,
                        lightcolor=BORDER_COLOR, darkcolor=BORDER_COLOR,
                        borderwidth=1, relief="flat", rowheight=24,
                        font=("Arial", 10))
        style.map("Treeview",
                  background=[("selected", "#2d3b4d")],
                  foreground=[("selected", "#eef1f5")],
                  bordercolor=[("focus", ACCENT_COLOR)])
        style.configure("Treeview.Heading",
                        background=SURFACE_COLOR, foreground=MUTED_FG,
                        bordercolor=BORDER_COLOR, lightcolor=BORDER_COLOR,
                        darkcolor=BORDER_COLOR, relief="flat",
                        padding=(8, 7), font=("Arial", 10, "bold"))
        style.map("Treeview.Heading",
                  background=[("active", SURFACE_ALT)],
                  foreground=[("active", FG_COLOR)])

        for orient in ("Vertical", "Horizontal"):
            style.configure(f"{orient}.TScrollbar",
                            background=BTN_BG, troughcolor=BG_COLOR,
                            bordercolor=BG_COLOR, arrowcolor=MUTED_FG,
                            lightcolor=BTN_BG, darkcolor=BTN_BG,
                            relief="flat", width=12)
            style.map(f"{orient}.TScrollbar",
                      background=[("active", BTN_HOVER), ("pressed", ACCENT_COLOR)],
                      arrowcolor=[("active", FG_COLOR)])

    def on_close(self):
        if self.conn and self.current_user:
            self.end_current_session()

        if self.conn:
            try:
                self.conn.close()
            except psycopg2.Error:
                pass

        self.root.destroy()

    def end_current_session(self):
        cur = self.conn.cursor()
        try:
            cur.execute(
                "UPDATE Sessions SET ended_at = NOW() WHERE session_id = %s AND ended_at IS NULL",
                (self.current_user["session_id"],)
            )
            cur.execute("SELECT set_config('application_name', 'gs_app', false)")
            self.conn.commit()
        except psycopg2.Error as e:
            self.conn.rollback()
            print(f"Ошибка завершения сессии: {e}")
        finally:
            cur.close()

    def cleanup_stale_sessions(self):
        cur = self.conn.cursor()
        try:
            cur.execute("""
                UPDATE Sessions s SET ended_at = NOW()
                WHERE s.ended_at IS NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM pg_stat_activity a
                      WHERE a.application_name = 'gs_session_' || s.session_id::text
                  )
            """)
            self.conn.commit()
        except psycopg2.Error as e:
            self.conn.rollback()
            print(f"Ошибка очистки сессий: {e}")
        finally:
            cur.close()

    def current_server(self):
        if not self.current_user or not self.current_user.get("session_id"):
            return None
        cur = self.conn.cursor()
        try:
            cur.execute("""
                SELECT r.region_name, srv.status
                FROM Sessions s
                JOIN Servers srv ON srv.server_id = s.server_id
                JOIN Regions r ON r.region_id = srv.region_id
                WHERE s.session_id = %s
            """, (self.current_user["session_id"],))
            return cur.fetchone()
        except psycopg2.Error:
            self.conn.rollback()
            return None
        finally:
            cur.close()

    def is_server_online(self):
        server = self.current_server()
        if server is None:
            return True
        return server[1] == "online"

    def require_server(self):
        if self.is_server_online():
            return True

        server = self.current_server()
        status = server[1] if server else None
        region = server[0] if server else None
        if status == "maintenance":
            state = "на техобслуживании"
        elif status == "offline":
            state = "отключён"
        else:
            state = "недоступен"

        text = f"Сервер региона {region} {state}." if region else f"Сервер {state}."
        if self.current_user and self.current_user["role"] == "admin":
            text += "\n\nИз меню сейчас доступна только панель «Сервера»."

        messagebox.showerror("Сервер отключен", text)
        self.show_main_menu()
        return False

    def clear_frame(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def create_button(self, parent, text, command, width=20, height=1,
                      font=("Arial", 11)):
        return RoundedButton(parent, text=text, command=command,
                             width=width, height=height, font=font)

    def create_label(self, parent, text, font=("Arial", 12), **kwargs):
        kwargs.setdefault("bg", BG_COLOR)
        kwargs.setdefault("fg", FG_COLOR)
        return tk.Label(parent, text=text, font=font, **kwargs)

    def create_card(self, parent, **kwargs):
        kwargs.setdefault("bg", SURFACE_COLOR)
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 1)
        kwargs.setdefault("highlightbackground", BORDER_COLOR)
        return tk.Frame(parent, **kwargs)

    def create_entry(self, parent, width=30, show=""):
        entry = tk.Entry(
            parent, width=width, bg=ENTRY_BG, fg=ENTRY_FG,
            insertbackground=FG_COLOR, show=show,
            relief=tk.FLAT, bd=0, highlightthickness=1,
            highlightbackground=BORDER_COLOR, highlightcolor=ACCENT_COLOR,
            selectbackground=ACCENT_COLOR, selectforeground="#ffffff",
            disabledbackground=SURFACE_COLOR, disabledforeground=MUTED_FG,
            font=("Arial", 12)
        )
        return entry

    def export_to_excel(self, data, filename, headers):
        if not data:
            messagebox.showwarning("Предупреждение", "Нет данных для экспорта.")
            return

        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            wb = Workbook()
            ws = wb.active
            ws.title = "Data"

            header_font = Font(bold=True, color="FFFFFFFF", size=11)
            header_fill = PatternFill(start_color="FF007ACC", end_color="FF007ACC", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")
            thin_border = Border(
                left=Side(style='thin'), right=Side(style='thin'),
                top=Side(style='thin'), bottom=Side(style='thin')
            )

            for col_num, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_num, value=header)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border

            for row_num, row_data in enumerate(data, 2):
                for col_num, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row_num, column=col_num, value=value)
                    cell.border = thin_border
                    if isinstance(value, datetime):
                        cell.number_format = 'YYYY-MM-DD HH:MM:SS'

            for col_cells in ws.columns:
                max_length = 0
                col_letter = col_cells[0].column_letter
                for cell in col_cells:
                    try:
                        length = len(str(cell.value or ""))
                        if length > max_length:
                            max_length = length
                    except:
                        pass
                adjusted_width = min(max_length + 4, 50)
                ws.column_dimensions[col_letter].width = adjusted_width

            filepath = f"{filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            wb.save(filepath)
            messagebox.showinfo("Успех", f"Файл сохранён:\n{filepath}")

        except ImportError:
            messagebox.showerror("Ошибка", "Библиотека openpyxl не установлена.\npip install openpyxl")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{e}")

    def show_auth_frame(self):
        self.clear_frame()
        self.current_user = None

        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        self.create_label(frame, "=== ГЛАВНОЕ МЕНЮ ===", font=("Arial", 16, "bold")).pack(pady=10)
        self.create_button(frame, "Войти", self.show_login).pack(pady=5)
        self.create_button(frame, "Регистрация", self.show_register).pack(pady=5)
        self.create_button(frame, "Выход", self.on_close).pack(pady=5)

    def show_login(self):
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        self.create_label(frame, "Вход", font=("Arial", 14, "bold")).pack(pady=10)

        self.create_label(frame, "Никнейм:").pack()
        username_entry = self.create_entry(frame)
        username_entry.pack(pady=5)

        self.create_label(frame, "Пароль:").pack()
        password_entry = self.create_entry(frame, show="*")
        password_entry.pack(pady=5)

        def do_login():
            username = username_entry.get().strip()
            password = password_entry.get()

            if not username or not password:
                messagebox.showwarning("Предупреждение", "Заполните все поля.")
                return

            self.cleanup_stale_sessions()
            cur = self.conn.cursor()
            try:
                cur.execute("""
                    SELECT u.user_id, u.username, u.password, r.role_name, u.region_id
                    FROM Users u
                    JOIN Roles r ON u.role_id = r.role_id
                    WHERE lower(u.username) = lower(%s)
                """, (username,))
                row = cur.fetchone()

                if not row or not check_password(password, row[2]):
                    messagebox.showerror("Ошибка", "Неверный никнейм или пароль.")
                    return

                user_id, uname, _, role_name, region_id = row

                ban = self._get_active_ban(cur, user_id)
                if ban:
                    expires = f"до {ban[2].strftime('%Y-%m-%d %H:%M')}" if ban[2] else "НАВСЕГДА"
                    messagebox.showerror("ЗАБАНЕН", f"Вы забанены {expires}\nПричина: {ban[1]}")
                    return

                cur.execute("""
                    SELECT srv.server_id, srv.status, r.region_name
                    FROM Servers srv
                    JOIN Regions r ON r.region_id = srv.region_id
                    WHERE srv.region_id = %s
                """, (region_id,))
                server = cur.fetchone()
                is_admin_login = role_name == "admin"
                if not server and is_admin_login:
                    cur.execute("""
                        SELECT srv.server_id, srv.status, r.region_name
                        FROM Servers srv
                        JOIN Regions r ON r.region_id = srv.region_id
                        ORDER BY srv.server_id
                        LIMIT 1
                    """)
                    server = cur.fetchone()
                if not server:
                    messagebox.showerror("Ошибка", "Для вашего региона не настроен сервер.")
                    return

                server_id, server_status, server_region = server
                if server_status != 'online' and not is_admin_login:
                    status_text = "ОТКЛЮЧЁН" if server_status == 'offline' else "НА ТЕХОБСЛУЖИВАНИИ"
                    messagebox.showerror(
                        "Сервер недоступен",
                        f"Сервер региона {server_region} сейчас {status_text}.\n"
                        f"Вход в игру невозможен, пока администратор не включит его."
                    )
                    return

                cur.execute(
                    "INSERT INTO Sessions (user_id, server_id) VALUES (%s, %s) RETURNING session_id",
                    (user_id, server_id)
                )
                session_id = cur.fetchone()[0]
                cur.execute("SELECT set_config('application_name', %s, false)",
                            (f"gs_session_{session_id}",))
                self.conn.commit()

                self.current_user = {
                    "user_id": user_id,
                    "username": uname,
                    "role": role_name,
                    "session_id": session_id
                }
                messagebox.showinfo("Успех", f"Добро пожаловать, {uname}!")
                self.show_main_menu()

            except psycopg2.Error as e:
                self.conn.rollback()
                messagebox.showerror("Ошибка", f"Ошибка входа:\n{e}")
            finally:
                cur.close()

        self.create_button(frame, "Войти", do_login).pack(pady=10)
        self.create_button(frame, "Назад", self.show_auth_frame).pack(pady=5)

    def show_register(self):
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        self.create_label(frame, "Регистрация", font=("Arial", 14, "bold")).pack(pady=10)

        self.create_label(frame, "Никнейм:").pack()
        username_entry = self.create_entry(frame)
        username_entry.pack(pady=5)

        self.create_label(frame, "Пароль (мин. 6 символов):").pack()
        password_entry = self.create_entry(frame, show="*")
        password_entry.pack(pady=5)

        self.create_label(frame, "Регион:").pack()
        region_var = tk.StringVar()
        region_combo = ttk.Combobox(frame, textvariable=region_var, state="readonly", width=27)
        region_combo.pack(pady=5)

        region_map = {}
        cur = self.conn.cursor()
        try:
            cur.execute("SELECT region_id, region_name FROM Regions ORDER BY region_name")
            for rid, rname in cur.fetchall():
                region_map[rname] = rid
            region_combo["values"] = list(region_map.keys())
        except psycopg2.Error as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить регионы:\n{e}")
        finally:
            cur.close()

        def do_register():
            username = username_entry.get().strip()
            password = password_entry.get()
            region_name = region_var.get()

            if not username:
                messagebox.showwarning("Предупреждение", "Никнейм не может быть пустым.")
                return
            if len(username) > 50:
                messagebox.showwarning("Предупреждение", "Никнейм не может быть длиннее 50 символов.")
                return
            if len(password) < 6:
                messagebox.showwarning("Предупреждение", "Пароль должен быть минимум 6 символов.")
                return
            if not region_name or region_name not in region_map:
                messagebox.showwarning("Предупреждение", "Выберите регион.")
                return

            cur = self.conn.cursor()
            try:
                cur.execute("SELECT role_id FROM Roles WHERE role_name = 'user'")
                role_row = cur.fetchone()
                if not role_row:
                    messagebox.showerror("Ошибка", "Роль 'user' не найдена в БД.")
                    return

                region_id = region_map[region_name]

                cur.execute(
                    "INSERT INTO Users (username, password, role_id, region_id) VALUES (%s, %s, %s, %s)",
                    (username, hash_password(password), role_row[0], region_id)
                )
                self.conn.commit()
                messagebox.showinfo("Успех", f"Пользователь '{username}' зарегистрирован.")
                self.show_auth_frame()

            except IntegrityError as e:
                self.conn.rollback()
                if getattr(e, "pgcode", None) == "23505":
                    messagebox.showerror("Ошибка", f"Никнейм '{username}' уже занят.")
                else:
                    messagebox.showerror("Ошибка", f"Ошибка целостности данных:\n{e}")
            except psycopg2.Error as e:
                self.conn.rollback()
                messagebox.showerror("Ошибка", f"Ошибка регистрации:\n{e}")
            finally:
                cur.close()

        self.create_button(frame, "Зарегистрироваться", do_register).pack(pady=10)
        self.create_button(frame, "Назад", self.show_auth_frame).pack(pady=5)

    def show_main_menu(self):
        self.clear_frame()

        is_admin = self.current_user["role"] == "admin"
        is_mod = self.current_user["role"] == "mod"
        server = self.current_server()
        server_region = server[0] if server else None
        server_status = server[1] if server else None
        server_online = self.is_server_online()
        role_name = self.current_user["role"]
        username = self.current_user["username"]
        role_color = {"admin": DANGER_COLOR, "mod": WARNING_COLOR}.get(role_name, ACCENT_COLOR)

        outer = tk.Frame(self.root, bg=BG_COLOR, padx=28, pady=22)
        outer.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(outer, bg=BG_COLOR)
        header.pack(fill=tk.X)

        title_frame = tk.Frame(header, bg=BG_COLOR)
        title_frame.pack(side=tk.LEFT, anchor="w")
        self.create_label(title_frame, "GAME SYSTEM", font=("Arial", 22, "bold")).pack(anchor="w")
        self.create_label(title_frame, "статистика, игры и модерация",
                          font=("Arial", 10), fg=MUTED_FG).pack(anchor="w")

        user_frame = tk.Frame(header, bg=BG_COLOR)
        user_frame.pack(side=tk.RIGHT, anchor="e")
        self.create_label(user_frame, username, font=("Arial", 13, "bold")).pack(anchor="e")
        self.create_label(user_frame, ROLE_LABELS.get(role_name, role_name.upper()),
                          font=("Arial", 10, "bold"),
                          fg=role_color).pack(anchor="e", pady=(2, 0))

        status = tk.Frame(outer, bg=BG_COLOR)
        status.pack(fill=tk.X, pady=(14, 16))
        if server_online:
            status_color = SUCCESS_COLOR
            status_text = (f"Сервер {server_region} — онлайн"
                           if server_region else "Сервер онлайн")
        elif server_status == "maintenance":
            status_color = WARNING_COLOR
            status_text = (f"Сервер {server_region} — на техобслуживании"
                           if server_region else "Сервер на техобслуживании")
        else:
            status_color = DANGER_COLOR
            status_text = (f"Сервер {server_region} — отключён"
                           if server_region else "Сервер отключён")
        if not server_online and is_admin:
            status_text += " · доступна только панель «Сервера»"
        dot = tk.Canvas(status, width=10, height=10, bg=BG_COLOR, highlightthickness=0)
        dot.create_oval(1, 1, 9, 9, fill=status_color, outline=status_color)
        dot.pack(side=tk.LEFT)
        self.create_label(status, "  " + status_text, font=("Arial", 10),
                          fg=status_color if not server_online else MUTED_FG).pack(side=tk.LEFT)

        content = tk.Frame(outer, bg=BG_COLOR)
        content.pack(fill=tk.BOTH, expand=True)
        content.grid_columnconfigure(0, weight=1, uniform="menu")
        content.grid_columnconfigure(1, weight=1, uniform="menu")
        content.grid_rowconfigure(0, weight=1)

        left = tk.Frame(content, bg=BG_COLOR)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right = tk.Frame(content, bg=BG_COLOR)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        def add_section(parent, title, buttons):
            if not buttons:
                return
            card = self.create_card(parent, padx=16, pady=12)
            card.pack(fill=tk.X, pady=(0, 12))
            self.create_label(card, title, font=("Arial", 10, "bold"),
                              fg=MUTED_FG, bg=SURFACE_COLOR).pack(anchor="w", pady=(0, 8))
            for text, command in buttons:
                self.create_button(card, text, command, width=26).pack(fill=tk.X, pady=3)

        def guarded(command):
            def action():
                if self.require_server():
                    command()
            return action

        data_buttons = [
            ("Просмотр сессий", guarded(self.show_sessions)),
            ("Результаты матчей", guarded(self.show_match_results)),
            ("Статистика игрока", guarded(self.show_player_stats)),
            ("Репорты", guarded(self.show_reports)),
        ]
        game_buttons = [
            ("Играть в Кликер", guarded(self.play_clicker)),
            ("Играть в Угадай число", guarded(self.play_guessnumber)),
            ("Играть в Крестики-нолики", guarded(self.play_tictactoe)),
        ]

        moderation_buttons = []
        if is_admin or is_mod:
            moderation_buttons += [
                ("Забанить пользователя", guarded(self.admin_ban)),
                ("Список банов / Разбан", guarded(self.show_bans_panel)),
            ]
            if is_admin:
                moderation_buttons += [
                    ("Выдать роль мода", guarded(self.admin_promote)),
                    ("Затереть статистику игрока", guarded(self.admin_wipe_stats)),
                ]
        if is_admin:
            moderation_buttons.append(("Сервера", self.admin_toggle_server))

        account_buttons = [
            ("Выйти из аккаунта", self.logout),
            ("Выход из программы", self.on_close),
        ]

        if moderation_buttons:
            add_section(left, "ИГРЫ", game_buttons)
            add_section(left, "ДАННЫЕ", data_buttons)
            add_section(right, "МОДЕРАЦИЯ", moderation_buttons)
            add_section(right, "АККАУНТ", account_buttons)
        elif game_buttons:
            add_section(left, "ИГРЫ", game_buttons)
            add_section(right, "ДАННЫЕ", data_buttons)
            add_section(right, "АККАУНТ", account_buttons)
        else:
            add_section(left, "ДАННЫЕ", data_buttons)
            add_section(right, "АККАУНТ", account_buttons)

    def logout(self):
        self.end_current_session()
        self.show_auth_frame()

    @staticmethod
    def format_duration(started, ended):
        finish = ended or datetime.now(started.tzinfo)
        total = max(0, int((finish - started).total_seconds()))
        if total < 60:
            return f"{total} с"
        minutes, seconds = divmod(total, 60)
        if minutes < 60:
            return f"{minutes} мин" if seconds == 0 else f"{minutes} мин {seconds:02d} с"
        hours, minutes = divmod(minutes, 60)
        return f"{hours} ч" if minutes == 0 else f"{hours} ч {minutes:02d} мин"

    def configure_result_tags(self, tree):
        game_tones = {
            "clicker": "#1d2531",
            "guessnumber": "#242030",
            "tictactoe": "#2b2419",
        }
        result_colors = {
            "win": SUCCESS_COLOR,
            "loss": DANGER_COLOR,
            "draw": WARNING_COLOR,
            "none": FG_COLOR,
        }
        for game, bg_tone in game_tones.items():
            for res, fg_color in result_colors.items():
                tree.tag_configure(f"{res}_{game}",
                                   background=bg_tone, foreground=fg_color)

    def show_sessions(self):
        self.cleanup_stale_sessions()
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        page_header = tk.Frame(frame, bg=BG_COLOR)
        page_header.pack(fill=tk.X, pady=(0, 6))
        self.create_label(page_header, "Сессии игроков", font=("Arial", 18, "bold")).pack(anchor="w")
        self.create_label(page_header, "Одна строка — одна сессия. Двойной клик покажет её матчи.",
                          font=("Arial", 10), fg=MUTED_FG).pack(anchor="w")

        columns = ("ID", "Ник", "Матчей", "Игры", "Начало", "Длительность")

        filter_frame = tk.Frame(frame, bg=BG_COLOR)
        filter_frame.pack(fill=tk.X, pady=5)

        self.create_label(filter_frame, "Фильтр по игре:").pack(side=tk.LEFT)
        game_var = tk.StringVar(value="Все")
        game_combo = ttk.Combobox(filter_frame, textvariable=game_var,
                                  values=["Все", *GAME_LABELS.values()], width=18)
        game_combo.pack(side=tk.LEFT, padx=5)

        self.create_label(filter_frame, "Поиск по нику:").pack(side=tk.LEFT, padx=(10, 0))
        search_entry = self.create_entry(filter_frame, width=16)
        search_entry.pack(side=tk.LEFT, padx=5)

        actions_frame = tk.Frame(frame, bg=BG_COLOR)
        actions_frame.pack(fill=tk.X, pady=(0, 6))

        table_frame = tk.Frame(frame, bg=BG_COLOR)
        table_frame.pack(fill=tk.BOTH, expand=True)

        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=16)
        col_widths = {"ID": 60, "Ник": 130, "Матчей": 70,
                      "Игры": 230, "Начало": 150, "Длительность": 120}
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=col_widths.get(col, 120), anchor="center")
        tree.column("Игры", anchor="w")
        tree.tag_configure("active", background="#1c2a21")
        tree.tag_configure("empty", foreground=MUTED_FG)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def load_data():
            for item in tree.get_children():
                tree.delete(item)

            chosen = game_var.get()
            game_filter = GAME_BY_LABEL.get(chosen, chosen.lower())
            search = search_entry.get().strip()

            conditions = []
            params = []

            if game_filter != "все":
                conditions.append("""
                    EXISTS (
                        SELECT 1 FROM Matches mf
                        JOIN Games gf ON gf.game_id = mf.game_id
                        WHERE mf.session_id = s.session_id
                          AND gf.game_name = %s
                    )""")
                params.append(game_filter)

            if search:
                conditions.append("u.username ILIKE %s")
                params.append(f"%{search}%")

            where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

            query = f"""
                SELECT s.session_id, u.username, s.started_at, s.ended_at,
                       COUNT(m.match_id) AS match_count,
                       COALESCE(string_agg(DISTINCT g.game_name, ',' ORDER BY g.game_name), '') AS games
                FROM Sessions s
                JOIN Users u ON s.user_id = u.user_id
                LEFT JOIN Matches m ON m.session_id = s.session_id
                LEFT JOIN Games g ON g.game_id = m.game_id
                {where_clause}
                GROUP BY s.session_id, u.username, s.started_at, s.ended_at
                ORDER BY s.started_at DESC
                LIMIT 100;
            """

            cur = self.conn.cursor()
            try:
                cur.execute(query, params)
                rows = cur.fetchall()
                for sid, username, started, ended, match_count, games_raw in rows:
                    games = ", ".join(
                        GAME_LABELS.get(g, g) for g in games_raw.split(",")
                    ) if games_raw else "—"
                    duration = self.format_duration(started, ended)
                    if ended is None:
                        duration = "идёт · " + duration
                        tags = ("active",)
                    else:
                        tags = () if match_count else ("empty",)
                    tree.insert("", tk.END,
                                values=(sid, username, match_count, games,
                                        started.strftime('%Y-%m-%d %H:%M'), duration),
                                tags=tags)
            except psycopg2.Error as e:
                messagebox.showerror("Ошибка", f"{e}")
            finally:
                cur.close()

        def open_selected_session(_event=None):
            selection = tree.selection()
            if not selection:
                return
            values = tree.item(selection[0], "values")
            try:
                session_id = int(values[0])
            except (TypeError, ValueError):
                return
            self.show_session_matches(session_id, values[1])

        tree.bind("<Double-1>", open_selected_session)

        self.create_button(actions_frame, "Экспорт в Excel",
                           lambda: self.export_to_excel(
                               [tree.item(item)['values'] for item in tree.get_children()],
                               "sessions",
                               columns
                           ), width=15).pack(side=tk.LEFT, padx=(0, 8))

        self.create_button(actions_frame, "Матчи сессии", open_selected_session,
                           width=15).pack(side=tk.LEFT, padx=(0, 8))

        self.create_button(actions_frame, "Применить фильтр", load_data,
                           width=15).pack(side=tk.LEFT)
        search_entry.bind("<Return>", lambda _e: load_data())
        game_combo.bind("<<ComboboxSelected>>", lambda _e: load_data())

        load_data()

        self.create_button(frame, "Назад", self.show_main_menu).pack(pady=10)

    def show_session_matches(self, session_id, username):
        win = tk.Toplevel(self.root)
        win.title(f"Сессия #{session_id} — {username}")
        win.configure(bg=BG_COLOR)
        win.geometry("840x430")
        win.transient(self.root)

        frame = tk.Frame(win, bg=BG_COLOR, padx=16, pady=14)
        frame.pack(fill=tk.BOTH, expand=True)

        self.create_label(frame, f"Матчи сессии #{session_id}",
                          font=("Arial", 15, "bold")).pack(anchor="w")
        self.create_label(frame, username, font=("Arial", 10),
                          fg=MUTED_FG).pack(anchor="w", pady=(0, 10))

        columns = ("MatchID", "Игра", "Результат", "Клики", "Попытки", "Начало")
        table_frame = tk.Frame(frame, bg=BG_COLOR)
        table_frame.pack(fill=tk.BOTH, expand=True)

        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        col_widths = {"MatchID": 80, "Игра": 140, "Результат": 110,
                      "Клики": 80, "Попытки": 90, "Начало": 170}
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=col_widths.get(col, 100), anchor="center")
        self.configure_result_tags(tree)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        cur = self.conn.cursor()
        try:
            cur.execute("""
                SELECT m.match_id, g.game_name, ms.result,
                       ms.click_count, ms.guess_attempts, m.started_at
                FROM Matches m
                JOIN Sessions s ON s.session_id = m.session_id
                JOIN Games g ON g.game_id = m.game_id
                LEFT JOIN MatchStats ms
                       ON ms.match_id = m.match_id AND ms.user_id = s.user_id
                WHERE m.session_id = %s
                ORDER BY m.started_at, m.match_id
            """, (session_id,))
            rows = cur.fetchall()
        except psycopg2.Error as e:
            messagebox.showerror("Ошибка", f"{e}", parent=win)
            self.create_button(frame, "Закрыть", win.destroy,
                               width=14).pack(pady=(10, 0))
            return
        finally:
            cur.close()

        for match_id, game, raw_result, clicks, guesses, started in rows:
            result = RESULT_LABELS.get(raw_result, "—")
            result_key = raw_result if raw_result in ("win", "loss", "draw") else "none"
            tree.insert("", tk.END,
                        values=(match_id, GAME_LABELS.get(game, game), result,
                                clicks if clicks is not None else "-",
                                guesses if guesses is not None else "-",
                                started.strftime('%Y-%m-%d %H:%M:%S')),
                        tags=(f"{result_key}_{game}",))

        if not rows:
            self.create_label(frame, "В этой сессии ещё нет матчей.",
                              fg=MUTED_FG).pack(pady=(8, 0))

        self.create_button(frame, "Закрыть", win.destroy,
                           width=14).pack(pady=(10, 0))

    def show_match_results(self):
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        page_header = tk.Frame(frame, bg=BG_COLOR)
        page_header.pack(fill=tk.X, pady=(0, 6))
        self.create_label(page_header, "Результаты матчей", font=("Arial", 18, "bold")).pack(anchor="w")
        self.create_label(page_header, "Цвет строки — игра, цвет текста — результат",
                          font=("Arial", 10), fg=MUTED_FG).pack(anchor="w")

        columns = ("MatchID", "Ник", "Игра", "Результат", "Клики", "Попытки", "Дата")

        filter_frame = tk.Frame(frame, bg=BG_COLOR)
        filter_frame.pack(fill=tk.X, pady=5)

        self.create_label(filter_frame, "Фильтр по игре:").pack(side=tk.LEFT)
        game_var = tk.StringVar(value="Все")
        game_combo = ttk.Combobox(filter_frame, textvariable=game_var,
                                  values=["Все", *GAME_LABELS.values()], width=18)
        game_combo.pack(side=tk.LEFT, padx=5)

        self.create_label(filter_frame, "Поиск по нику:").pack(side=tk.LEFT, padx=(10, 0))
        search_entry = self.create_entry(filter_frame, width=16)
        search_entry.pack(side=tk.LEFT, padx=5)

        legend = tk.Frame(frame, bg=BG_COLOR)
        legend.pack(fill=tk.X, pady=(0, 6))
        self.create_label(legend, "Результат:", font=("Arial", 9),
                          fg=MUTED_FG).pack(side=tk.LEFT)
        for label, color in (("Победа", SUCCESS_COLOR),
                             ("Поражение", DANGER_COLOR),
                             ("Ничья", WARNING_COLOR)):
            swatch = tk.Canvas(legend, width=10, height=10, bg=BG_COLOR,
                               highlightthickness=0)
            swatch.create_oval(1, 1, 9, 9, fill=color, outline=color)
            swatch.pack(side=tk.LEFT, padx=(8, 0))
            self.create_label(legend, label, font=("Arial", 9),
                              fg=color).pack(side=tk.LEFT, padx=(4, 0))

        self.create_label(legend, "Игры:", font=("Arial", 9),
                          fg=MUTED_FG).pack(side=tk.LEFT, padx=(16, 0))
        for game in GAME_ORDER:
            swatch = tk.Canvas(legend, width=10, height=10, bg=BG_COLOR,
                               highlightthickness=0)
            swatch.create_oval(1, 1, 9, 9, fill=GAME_COLORS[game],
                               outline=GAME_COLORS[game])
            swatch.pack(side=tk.LEFT, padx=(8, 0))
            self.create_label(legend, GAME_LABELS[game], font=("Arial", 9),
                              fg=GAME_COLORS[game]).pack(side=tk.LEFT, padx=(4, 0))

        table_frame = tk.Frame(frame, bg=BG_COLOR)
        table_frame.pack(fill=tk.BOTH, expand=True)

        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=16)
        col_widths = {
            "MatchID": 80, "Ник": 130, "Игра": 120, "Результат": 100,
            "Клики": 90, "Попытки": 90, "Дата": 150,
        }
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=col_widths.get(col, 120), anchor="center")

        self.configure_result_tags(tree)

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def load_data():
            for item in tree.get_children():
                tree.delete(item)

            chosen = game_var.get()
            game_filter = GAME_BY_LABEL.get(chosen, chosen.lower())
            search = search_entry.get().strip()

            conditions = []
            params = []

            if game_filter != "все":
                conditions.append("g.game_name = %s")
                params.append(game_filter)

            if search:
                conditions.append("u.username ILIKE %s")
                params.append(f"%{search}%")

            where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

            query = f"""
                SELECT m.match_id, u.username, g.game_name, ms.result,
                       ms.click_count, ms.guess_attempts, m.started_at
                FROM Matches m
                JOIN Sessions s ON m.session_id = s.session_id
                JOIN Users u ON s.user_id = u.user_id
                JOIN Games g ON m.game_id = g.game_id
                LEFT JOIN MatchStats ms ON ms.match_id = m.match_id AND ms.user_id = u.user_id
                {where_clause}
                ORDER BY m.started_at DESC
                LIMIT 100;
            """

            cur = self.conn.cursor()
            try:
                cur.execute(query, params)
                rows = cur.fetchall()
                for r in rows:
                    clicks = str(r[4]) if r[4] is not None else "-"
                    guesses = str(r[5]) if r[5] is not None else "-"
                    raw_result = r[3]
                    result = RESULT_LABELS.get(raw_result, "—")
                    date = r[6].strftime('%Y-%m-%d %H:%M')
                    result_key = raw_result if raw_result in ("win", "loss", "draw") else "none"
                    game_label = GAME_LABELS.get(r[2], r[2] or "—")
                    tree.insert("", tk.END,
                                values=(r[0], r[1], game_label, result, clicks, guesses, date),
                                tags=(f"{result_key}_{r[2]}",))
            except psycopg2.Error as e:
                messagebox.showerror("Ошибка", f"{e}")
            finally:
                cur.close()

        self.create_button(filter_frame, "Экспорт в Excel",
                           lambda: self.export_to_excel(
                               [tree.item(item)['values'] for item in tree.get_children()],
                               "match_stats",
                               columns
                           ), width=15).pack(side=tk.LEFT, padx=5)

        self.create_button(filter_frame, "Применить фильтр", load_data,
                           width=15).pack(side=tk.LEFT, padx=5)
        search_entry.bind("<Return>", lambda _e: load_data())
        game_combo.bind("<<ComboboxSelected>>", lambda _e: load_data())

        load_data()

        self.create_button(frame, "Назад", self.show_main_menu).pack(pady=10)

    def show_player_stats(self):
        self.clear_frame()
        self.root.geometry("1050x720")

        frame = tk.Frame(self.root, bg=BG_COLOR, padx=24, pady=18)
        frame.pack(expand=True, fill=tk.BOTH)

        header = tk.Frame(frame, bg=BG_COLOR)
        header.pack(fill=tk.X)
        self.create_label(header, "Статистика игрока", font=("Arial", 20, "bold")).pack(anchor="w")
        self.create_label(header, "Введите никнейм, чтобы увидеть сводку и графики",
                          font=("Arial", 11), fg=MUTED_FG).pack(anchor="w", pady=(2, 0))

        search_card = self.create_card(frame, padx=14, pady=10)
        search_card.pack(fill=tk.X, pady=(14, 12))

        search_frame = tk.Frame(search_card, bg=SURFACE_COLOR)
        search_frame.pack(fill=tk.X)
        self.create_label(search_frame, "Никнейм", font=("Arial", 11),
                          fg=MUTED_FG, bg=SURFACE_COLOR).pack(side=tk.LEFT)
        username_entry = self.create_entry(search_frame, width=24)
        username_entry.insert(0, self.current_user["username"])
        username_entry.pack(side=tk.LEFT, padx=(10, 10))

        result_frame = tk.Frame(frame, bg=BG_COLOR)
        result_frame.pack(fill=tk.BOTH, expand=True)

        last_stats = {}

        def load_stats():
            for widget in result_frame.winfo_children():
                widget.destroy()
            last_stats.clear()

            username = username_entry.get().strip()
            if not username:
                messagebox.showwarning("Предупреждение", "Введите никнейм.")
                return

            cur = self.conn.cursor()
            try:
                cur.execute("""
                    SELECT u.user_id, u.username, r.role_name, reg.region_name
                    FROM Users u
                    JOIN Roles r ON r.role_id = u.role_id
                    JOIN Regions reg ON reg.region_id = u.region_id
                    WHERE lower(u.username) = lower(%s)
                """, (username,))
                user_row = cur.fetchone()
                if not user_row:
                    messagebox.showerror("Ошибка", f"Игрок '{username}' не найден.")
                    return

                user_id, uname, role_name, region_name = user_row

                cur.execute("""
                    SELECT
                        MAX(ms.click_count) FILTER (WHERE g.game_name = 'clicker') AS pb_clicks,
                        MIN(ms.guess_attempts) FILTER (WHERE g.game_name = 'guessnumber' AND ms.result = 'win') AS pb_guesses,
                        COUNT(*) FILTER (WHERE g.game_name = 'tictactoe' AND ms.result = 'win')  AS ttt_wins,
                        COUNT(*) FILTER (WHERE g.game_name = 'tictactoe' AND ms.result = 'loss') AS ttt_losses,
                        COUNT(*) FILTER (WHERE g.game_name = 'tictactoe' AND ms.result = 'draw') AS ttt_draws
                    FROM MatchStats ms
                    JOIN Games g ON ms.game_id = g.game_id
                    WHERE ms.user_id = %s
                """, (user_id,))
                pb_clicks, pb_guesses, wins, losses, draws = cur.fetchone()

                cur.execute("""
                    SELECT g.game_name, COUNT(*)
                    FROM MatchStats ms
                    JOIN Games g ON ms.game_id = g.game_id
                    WHERE ms.user_id = %s
                    GROUP BY g.game_name
                """, (user_id,))
                game_counts = dict(cur.fetchall())

            except psycopg2.Error as e:
                messagebox.showerror("Ошибка", f"{e}")
                return
            finally:
                cur.close()

            total_ttt = wins + losses + draws
            winrate = (wins / total_ttt * 100) if total_ttt > 0 else 0.0
            total_games = sum(game_counts.values())

            if total_ttt == 0:
                winrate_color = MUTED_FG
            elif winrate >= 60:
                winrate_color = SUCCESS_COLOR
            elif winrate >= 40:
                winrate_color = WARNING_COLOR
            else:
                winrate_color = DANGER_COLOR

            pb_clicks_text = str(pb_clicks) if pb_clicks is not None else "—"
            pb_guesses_text = str(pb_guesses) if pb_guesses is not None else "—"

            profile = self.create_card(result_frame, padx=18, pady=14)
            profile.pack(fill=tk.X)

            avatar = tk.Canvas(profile, width=58, height=58, bg=SURFACE_COLOR,
                               highlightthickness=0)
            avatar.pack(side=tk.LEFT, padx=(0, 14))
            avatar.create_oval(2, 2, 56, 56, fill=ACCENT_COLOR,
                               outline=ACCENT_HOVER, width=2)
            avatar.create_text(29, 29, text=uname[:1].upper(), fill="#ffffff",
                               font=("Arial", 20, "bold"))

            total_box = tk.Frame(profile, bg=SURFACE_COLOR)
            total_box.pack(side=tk.RIGHT, anchor="e", padx=(12, 0))
            self.create_label(total_box, "ВСЕГО МАТЧЕЙ", font=("Arial", 9, "bold"),
                              fg=MUTED_FG, bg=SURFACE_COLOR).pack(anchor="e")
            self.create_label(total_box, str(total_games), font=("Arial", 22, "bold"),
                              fg=ACCENT_HOVER, bg=SURFACE_COLOR).pack(anchor="e")

            info = tk.Frame(profile, bg=SURFACE_COLOR)
            info.pack(side=tk.LEFT, fill=tk.X, expand=True)
            self.create_label(info, uname, font=("Arial", 17, "bold"),
                              bg=SURFACE_COLOR).pack(anchor="w")
            role_color = {"admin": DANGER_COLOR, "mod": WARNING_COLOR}.get(role_name, ACCENT_COLOR)
            self.create_label(info, f"{ROLE_LABELS.get(role_name, role_name)}  ·  {region_name}",
                              font=("Arial", 10),
                              fg=role_color, bg=SURFACE_COLOR).pack(anchor="w", pady=(2, 0))

            stats_row = tk.Frame(result_frame, bg=BG_COLOR)
            stats_row.pack(fill=tk.X, pady=12)
            for i in range(4):
                stats_row.grid_columnconfigure(i, weight=1, uniform="stat")

            stat_cards = [
                ("PB КЛИКЕР", pb_clicks_text, "кликов", ACCENT_COLOR),
                ("PB УГАДАЙ ЧИСЛО", pb_guesses_text, "попыток", GAME_COLORS["guessnumber"]),
                ("КРЕСТИКИ-НОЛИКИ", f"{wins} / {losses} / {draws}", "W / L / D",
                 GAME_COLORS["tictactoe"]),
                ("WINRATE TTT", f"{winrate:.1f}%", f"{total_ttt} матчей", winrate_color),
            ]
            for i, (title, value, sub, color) in enumerate(stat_cards):
                card = self.create_card(stats_row, padx=14, pady=12)
                card.grid(row=0, column=i, sticky="nsew",
                          padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
                self.create_label(card, title, font=("Arial", 9, "bold"),
                                  fg=MUTED_FG, bg=SURFACE_COLOR).pack(anchor="w")
                self.create_label(card, value, font=("Arial", 18, "bold"),
                                  fg=color, bg=SURFACE_COLOR).pack(anchor="w", pady=(4, 0))
                self.create_label(card, sub, font=("Arial", 10),
                                  fg=MUTED_FG, bg=SURFACE_COLOR).pack(anchor="w")

            charts = tk.Frame(result_frame, bg=BG_COLOR)
            charts.pack(fill=tk.BOTH, expand=True)
            charts.grid_columnconfigure(0, weight=1, uniform="chart")
            charts.grid_columnconfigure(1, weight=1, uniform="chart")
            charts.grid_rowconfigure(0, weight=1)

            pie_card = self.create_card(charts, padx=16, pady=12)
            pie_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            self.create_label(pie_card, "Распределение игр", font=("Arial", 13, "bold"),
                              bg=SURFACE_COLOR).pack(anchor="w")
            pie_body = tk.Frame(pie_card, bg=SURFACE_COLOR)
            pie_body.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

            pie_canvas = tk.Canvas(pie_body, width=190, height=190, bg=SURFACE_COLOR,
                                   highlightthickness=0)
            pie_canvas.pack(side=tk.LEFT, padx=(0, 18))
            draw_game_donut(pie_canvas, game_counts)

            legend = tk.Frame(pie_body, bg=SURFACE_COLOR)
            legend.pack(side=tk.LEFT, anchor="n", fill=tk.X, expand=True, pady=(12, 0))
            for game in GAME_ORDER:
                count = game_counts.get(game, 0)
                pct = (count / total_games * 100) if total_games else 0.0
                row = tk.Frame(legend, bg=SURFACE_COLOR)
                row.pack(fill=tk.X, pady=5)
                swatch = tk.Canvas(row, width=12, height=12, bg=SURFACE_COLOR,
                                   highlightthickness=0)
                swatch.create_oval(1, 1, 11, 11, fill=GAME_COLORS[game],
                                   outline=GAME_COLORS[game])
                swatch.pack(side=tk.LEFT)
                self.create_label(row, GAME_LABELS[game], font=("Arial", 11),
                                  bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(8, 0))
                self.create_label(row, f"{count} · {pct:.0f}%", font=("Arial", 11),
                                  fg=MUTED_FG, bg=SURFACE_COLOR).pack(side=tk.RIGHT)

            wr_card = self.create_card(charts, padx=16, pady=12)
            wr_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
            self.create_label(wr_card, "Winrate крестиков-ноликов", font=("Arial", 13, "bold"),
                              bg=SURFACE_COLOR).pack(anchor="w")
            wr_body = tk.Frame(wr_card, bg=SURFACE_COLOR)
            wr_body.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

            gauge = tk.Canvas(wr_body, width=180, height=180, bg=SURFACE_COLOR,
                              highlightthickness=0)
            gauge.pack(side=tk.LEFT, padx=(0, 20))
            draw_winrate_gauge(gauge, winrate, total_ttt, winrate_color)

            breakdown = tk.Frame(wr_body, bg=SURFACE_COLOR)
            breakdown.pack(side=tk.LEFT, anchor="n", fill=tk.X, expand=True, pady=(16, 0))
            for label, value, color in (("Победы", wins, SUCCESS_COLOR),
                                        ("Поражения", losses, DANGER_COLOR),
                                        ("Ничьи", draws, WARNING_COLOR)):
                row = tk.Frame(breakdown, bg=SURFACE_COLOR)
                row.pack(fill=tk.X, pady=6)
                swatch = tk.Canvas(row, width=12, height=12, bg=SURFACE_COLOR,
                                   highlightthickness=0)
                swatch.create_oval(1, 1, 11, 11, fill=color, outline=color)
                swatch.pack(side=tk.LEFT)
                self.create_label(row, label, font=("Arial", 11),
                                  bg=SURFACE_COLOR).pack(side=tk.LEFT, padx=(8, 0))
                self.create_label(row, str(value), font=("Arial", 12, "bold"),
                                  fg=color, bg=SURFACE_COLOR).pack(side=tk.RIGHT)

            last_stats["username"] = uname
            last_stats["row"] = (
                uname,
                pb_clicks_text,
                pb_guesses_text,
                wins, losses, draws,
                f"{winrate:.1f}%"
            )

        def export_stats():
            if not last_stats:
                messagebox.showwarning("Предупреждение", "Сначала покажите статистику игрока.")
                return

            headers = ("Никнейм", "PB Кликер", "PB Угадай число", "TTT Win", "TTT Loss", "TTT Draw", "TTT Winrate")
            self.export_to_excel([last_stats["row"]], f"player_stats_{last_stats['username']}", headers)

        self.create_button(search_frame, "Показать", load_stats).pack(side=tk.LEFT, padx=(0, 8))
        self.create_button(search_frame, "Экспорт в Excel", export_stats).pack(side=tk.LEFT)
        username_entry.bind("<Return>", lambda _e: load_stats())

        self.create_button(frame, "Назад", self.show_main_menu, width=20).pack(pady=(12, 0))

        load_stats()

    def show_reports(self):
        self.clear_frame()
        self.root.geometry("1150x650")

        role = self.current_user["role"]
        is_admin = role == "admin"
        is_mod = role == "mod"

        frame = tk.Frame(self.root, bg=BG_COLOR, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        self.create_label(frame, "Репорты", font=("Arial", 16, "bold")).pack(pady=5)

        content = tk.Frame(frame, bg=BG_COLOR)
        content.pack(fill=tk.BOTH, expand=True)

        player_tree = None
        pending_tree = None

        if not is_admin:
            left = tk.Frame(content, bg=BG_COLOR)
            left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

            search_frame = tk.Frame(left, bg=BG_COLOR)
            search_frame.pack(fill=tk.X, pady=(0, 5))
            self.create_label(search_frame, "Поиск:").pack(side=tk.LEFT)
            search_entry = self.create_entry(search_frame, width=20)
            search_entry.pack(side=tk.LEFT, padx=5)
            self.create_button(search_frame, "Найти", lambda: load_players(), width=10).pack(side=tk.LEFT)

            player_columns = ("ID", "Ник", "Роль", "PB кликер", "PB угадай", "TTT W/L/D", "Winrate")
            player_tree = ttk.Treeview(left, columns=player_columns, show="headings", height=17)
            for col in player_columns:
                player_tree.heading(col, text=col)
                player_tree.column(col, width=90)
            player_tree.column("ID", width=45)
            player_tree.column("Ник", width=110)
            player_tree.pack(fill=tk.BOTH, expand=True)

            player_scroll = ttk.Scrollbar(left, orient=tk.VERTICAL, command=player_tree.yview)
            player_tree.configure(yscrollcommand=player_scroll.set)
            player_scroll.pack(side=tk.RIGHT, fill=tk.Y)

            def load_players():
                for item in player_tree.get_children():
                    player_tree.delete(item)

                search = search_entry.get().strip()
                pattern = f"%{search}%"

                cur = self.conn.cursor()
                try:
                    cur.execute("""
                        SELECT u.user_id, u.username, r.role_name,
                               MAX(ms.click_count) FILTER (WHERE g.game_name = 'clicker') AS pb_clicks,
                               MIN(ms.guess_attempts) FILTER (WHERE g.game_name = 'guessnumber'
                                                              AND ms.result = 'win') AS pb_guesses,
                               COUNT(*) FILTER (WHERE g.game_name = 'tictactoe'
                                                AND ms.result = 'win')  AS wins,
                               COUNT(*) FILTER (WHERE g.game_name = 'tictactoe'
                                                AND ms.result = 'loss') AS losses,
                               COUNT(*) FILTER (WHERE g.game_name = 'tictactoe'
                                                AND ms.result = 'draw') AS draws
                        FROM Users u
                        JOIN Roles r ON r.role_id = u.role_id
                        LEFT JOIN MatchStats ms ON ms.user_id = u.user_id
                        LEFT JOIN Games g ON g.game_id = ms.game_id
                        WHERE u.user_id <> %s
                          AND u.username ILIKE %s
                        GROUP BY u.user_id, u.username, r.role_name
                        ORDER BY u.username
                        LIMIT 200
                    """, (self.current_user["user_id"], pattern))
                    rows = cur.fetchall()
                except psycopg2.Error as e:
                    messagebox.showerror("Ошибка", f"{e}")
                    return
                finally:
                    cur.close()

                for uid, uname, role_name, pb_clicks, pb_guesses, wins, losses, draws in rows:
                    total = (wins or 0) + (losses or 0) + (draws or 0)
                    winrate = f"{(wins or 0) / total * 100:.1f}%" if total else "-"
                    player_tree.insert("", tk.END, values=(
                        uid, uname, role_name,
                        pb_clicks if pb_clicks is not None else "-",
                        pb_guesses if pb_guesses is not None else "-",
                        f"{wins or 0}/{losses or 0}/{draws or 0}",
                        winrate
                    ))

            def do_report():
                selected = player_tree.selection()
                if not selected:
                    messagebox.showwarning("Предупреждение", "Выберите игрока в списке.")
                    return

                values = player_tree.item(selected[0])["values"]
                target_id, target_name = int(values[0]), values[1]

                reason = simpledialog.askstring(
                    "Репорт",
                    f"Причина жалобы на '{target_name}':"
                )
                if reason is None:
                    return
                reason = reason.strip()
                if not reason:
                    messagebox.showwarning("Предупреждение", "Причина не может быть пустой.")
                    return

                cur = self.conn.cursor()
                try:
                    cur.execute(
                        "INSERT INTO Reports (reporter_id, target_user_id, reason) "
                        "VALUES (%s, %s, %s)",
                        (self.current_user["user_id"], target_id, reason[:1000])
                    )
                    self.conn.commit()
                    messagebox.showinfo("Успех", "Репорт отправлен модератору.")
                except IntegrityError:
                    self.conn.rollback()
                    messagebox.showwarning(
                        "Предупреждение",
                        "У вас уже есть активный репорт на этого игрока."
                    )
                except psycopg2.Error as e:
                    self.conn.rollback()
                    messagebox.showerror("Ошибка", f"{e}")
                finally:
                    cur.close()

            btn_frame = tk.Frame(left, bg=BG_COLOR)
            btn_frame.pack(fill=tk.X, pady=5)
            self.create_button(btn_frame, "Пожаловаться", do_report, width=16).pack(side=tk.LEFT, padx=2)
            self.create_button(btn_frame, "Обновить", load_players, width=10).pack(side=tk.LEFT, padx=2)

            load_players()

        if is_admin or is_mod:
            right = tk.Frame(content, bg=BG_COLOR)
            right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                       padx=(5, 0) if not is_admin else 0)

            title = ("Репорты, переданные админу" if is_admin
                     else "Репорты, ожидающие модератора")
            self.create_label(right, title, font=("Arial", 13, "bold")).pack(pady=(0, 5))

            if is_mod:
                self.create_label(
                    right,
                    "Можно забанить до 7 дней. Нужен больший срок — передайте админу.",
                    font=("Arial", 10)
                ).pack(pady=(0, 5))

            pending_columns = ("ID", "TargetID", "От кого", "На кого", "Причина", "Создан")
            pending_tree = ttk.Treeview(
                right, columns=pending_columns, show="headings", height=17,
                displaycolumns=("ID", "От кого", "На кого", "Причина", "Создан")
            )
            for col in pending_columns:
                pending_tree.heading(col, text=col)
                pending_tree.column(col, width=95)
            pending_tree.column("ID", width=45)
            pending_tree.column("На кого", width=100)
            pending_tree.column("Причина", width=190)
            pending_tree.column("Создан", width=110)
            pending_tree.pack(fill=tk.BOTH, expand=True)

            pending_scroll = ttk.Scrollbar(right, orient=tk.VERTICAL, command=pending_tree.yview)
            pending_tree.configure(yscrollcommand=pending_scroll.set)
            pending_scroll.pack(side=tk.RIGHT, fill=tk.Y)

            expected_status = "pending_admin" if is_admin else "pending_mod"

            def load_pending():
                for item in pending_tree.get_children():
                    pending_tree.delete(item)

                cur = self.conn.cursor()
                try:
                    cur.execute("""
                        SELECT rp.report_id, rp.target_user_id,
                               u1.username, u2.username, rp.reason, rp.created_at
                        FROM Reports rp
                        JOIN Users u1 ON u1.user_id = rp.reporter_id
                        JOIN Users u2 ON u2.user_id = rp.target_user_id
                        WHERE rp.status = %s
                        ORDER BY rp.created_at
                    """, (expected_status,))
                    rows = cur.fetchall()
                except psycopg2.Error as e:
                    messagebox.showerror("Ошибка", f"{e}")
                    return
                finally:
                    cur.close()

                for report_id, target_id, reporter, target, reason, created in rows:
                    pending_tree.insert("", tk.END, values=(
                        report_id, target_id, reporter, target, reason,
                        created.strftime('%Y-%m-%d %H:%M')
                    ))

            def selected_report():
                selected = pending_tree.selection()
                if not selected:
                    messagebox.showwarning("Предупреждение", "Выберите репорт в списке.")
                    return None
                values = pending_tree.item(selected[0])["values"]
                return int(values[0]), int(values[1]), values[3], values[4]

            def ban_from_report():
                data = selected_report()
                if not data:
                    return
                report_id, target_id, target_name, reason = data

                if target_id == self.current_user["user_id"]:
                    messagebox.showwarning("Предупреждение", "Нельзя обработать репорт на самого себя.")
                    return

                cur = self.conn.cursor()
                try:
                    cur.execute("""
                        SELECT r.role_name FROM Users u
                        JOIN Roles r ON r.role_id = u.role_id
                        WHERE u.user_id = %s
                    """, (target_id,))
                    row = cur.fetchone()
                    if not row:
                        messagebox.showerror("Ошибка", f"Пользователь '{target_name}' не найден.")
                        return
                    target_role = row[0]

                    if not is_admin and target_role != "user":
                        messagebox.showwarning(
                            "Предупреждение",
                            "Модератор может банить только пользователей с ролью 'user'.\n"
                            "Передайте репорт админу."
                        )
                        return

                    active_ban = self._get_active_ban(cur, target_id)
                    if active_ban:
                        expires_str = (
                            f"до {active_ban[2].strftime('%Y-%m-%d %H:%M')}"
                            if active_ban[2] else "НАВСЕГДА"
                        )
                        messagebox.showwarning(
                            "Предупреждение",
                            f"Пользователь '{target_name}' уже имеет активный бан ({expires_str}).\n"
                            "Отклоните дублирующий репорт или сначала снимите текущий бан."
                        )
                        return

                    days = self._prompt_ban_days(is_admin)
                    if days is None:
                        return

                    if days == 0:
                        confirm = messagebox.askyesno(
                            "Подтверждение",
                            f"Забанить '{target_name}' НАВСЕГДА по репорту #{report_id}?\n"
                            "Вся статистика игрока (PB, W/L/D) будет удалена безвозвратно."
                        )
                        if not confirm:
                            return

                    ban_reason = f"Репорт #{report_id}: {reason}"
                    ban_days, expires_text, stats_wiped = self._apply_ban(
                        cur, target_id, ban_reason, days
                    )

                    cur.execute("""
                        UPDATE Reports
                        SET status = 'banned',
                            resolved_at = NOW(),
                            resolved_by = %s,
                            ban_days = %s
                        WHERE report_id = %s
                          AND status = %s
                    """, (self.current_user["user_id"], ban_days,
                          report_id, expected_status))

                    if cur.rowcount == 0:
                        self.conn.rollback()
                        messagebox.showwarning(
                            "Предупреждение",
                            "Этот репорт уже обработан кем-то другим."
                        )
                        return

                    self.conn.commit()
                    msg = f"Пользователь '{target_name}' забанен ({expires_text}).\n"
                    msg += "Статистика затёрта, репорт закрыт." if stats_wiped else "Репорт закрыт."
                    messagebox.showinfo("Успех", msg)

                except psycopg2.Error as e:
                    self.conn.rollback()
                    messagebox.showerror("Ошибка", f"{e}")
                finally:
                    cur.close()

                load_pending()
                if player_tree is not None:
                    load_players()

            def escalate_report():
                data = selected_report()
                if not data:
                    return
                report_id, target_id, _, _ = data

                if target_id == self.current_user["user_id"]:
                    messagebox.showwarning("Предупреждение", "Нельзя обработать репорт на самого себя.")
                    return

                cur = self.conn.cursor()
                try:
                    cur.execute("""
                        UPDATE Reports
                        SET status = 'pending_admin',
                            escalated_at = NOW(),
                            escalated_by = %s
                        WHERE report_id = %s
                          AND status = 'pending_mod'
                    """, (self.current_user["user_id"], report_id))

                    if cur.rowcount == 0:
                        self.conn.rollback()
                        messagebox.showwarning("Предупреждение", "Этот репорт уже обработан кем-то другим.")
                        return

                    self.conn.commit()
                    messagebox.showinfo("Успех", "Репорт передан админу.")
                except psycopg2.Error as e:
                    self.conn.rollback()
                    messagebox.showerror("Ошибка", f"{e}")
                finally:
                    cur.close()

                load_pending()

            def reject_report():
                data = selected_report()
                if not data:
                    return
                report_id, target_id, _, _ = data

                if target_id == self.current_user["user_id"]:
                    messagebox.showwarning("Предупреждение", "Нельзя обработать репорт на самого себя.")
                    return

                cur = self.conn.cursor()
                try:
                    cur.execute("""
                        UPDATE Reports
                        SET status = 'rejected',
                            resolved_at = NOW(),
                            resolved_by = %s
                        WHERE report_id = %s
                          AND status = %s
                    """, (self.current_user["user_id"], report_id, expected_status))

                    if cur.rowcount == 0:
                        self.conn.rollback()
                        messagebox.showwarning("Предупреждение", "Этот репорт уже обработан кем-то другим.")
                        return

                    self.conn.commit()
                    messagebox.showinfo("Успех", "Репорт отклонён.")
                except psycopg2.Error as e:
                    self.conn.rollback()
                    messagebox.showerror("Ошибка", f"{e}")
                finally:
                    cur.close()

                load_pending()

            pending_btn_frame = tk.Frame(right, bg=BG_COLOR)
            pending_btn_frame.pack(fill=tk.X, pady=5)
            self.create_button(pending_btn_frame, "Забанить", ban_from_report, width=12).pack(side=tk.LEFT, padx=2)
            if is_mod:
                self.create_button(pending_btn_frame, "Передать админу", escalate_report, width=16).pack(side=tk.LEFT, padx=2)
            self.create_button(pending_btn_frame, "Отклонить", reject_report, width=12).pack(side=tk.LEFT, padx=2)
            self.create_button(pending_btn_frame, "Обновить", load_pending, width=10).pack(side=tk.LEFT, padx=2)

            load_pending()

        self.create_button(frame, "Назад", self.show_main_menu).pack(pady=8)

    def get_game_id(self, game_name):
        cur = self.conn.cursor()
        try:
            cur.execute("SELECT game_id FROM Games WHERE game_name = %s", (game_name,))
            row = cur.fetchone()
            if not row:
                messagebox.showerror("Ошибка", f"Игра '{game_name}' не найдена в БД.")
                return None
            return row[0]
        except psycopg2.Error as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"Не удалось загрузить игру:\n{e}")
            return None
        finally:
            cur.close()

    def save_match_result(self, game_id, user_id, started_monotonic,
                          click_count=None, guess_attempts=None, result=None):
        elapsed_sec = max(0.0, time.monotonic() - started_monotonic)
        cur = self.conn.cursor()
        try:
            cur.execute(
                """INSERT INTO Matches (session_id, game_id, started_at, ended_at)
                   VALUES (%s, %s, NOW() - (%s * interval '1 second'), NOW())
                   RETURNING match_id""",
                (self.current_user["session_id"], game_id, elapsed_sec)
            )
            match_id = cur.fetchone()[0]

            cur.execute(
                """INSERT INTO MatchStats (match_id, user_id, game_id, click_count, guess_attempts, result)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (match_id, user_id, game_id, click_count, guess_attempts, result)
            )
            self.conn.commit()
        except psycopg2.Error as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"Не удалось сохранить результат:\n{e}")
        finally:
            cur.close()

    def play_clicker(self):
        if not self.require_server():
            return
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        game_id = self.get_game_id('clicker')
        if not game_id:
            self.show_main_menu()
            return

        clicks = 0
        time_left = 10
        running = False
        started = False
        started_mono = None
        after_id = None

        label = self.create_label(frame, "Жмите КЛИК, чтобы начать!", font=("Arial", 20))
        label.pack(pady=20)

        clicks_label = self.create_label(frame, f"Кликов: {clicks}", font=("Arial", 16))
        clicks_label.pack(pady=10)

        time_label = self.create_label(frame, f"Время: {time_left}с", font=("Arial", 16))
        time_label.pack(pady=10)

        def countdown():
            nonlocal time_left, running, after_id
            if time_left > 0 and running:
                time_left -= 1
                time_label.config(text=f"Время: {time_left}с")
                after_id = self.root.after(1000, countdown)
            elif running:
                running = False
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono, click_count=clicks
                )
                label.config(text=f"Готово! Кликов: {clicks}")
                click_btn.config(state=tk.DISABLED)
                messagebox.showinfo("Результат", f"Вы сделали {clicks} кликов!")
                self.root.after(100, self.show_main_menu)

        def on_click():
            nonlocal clicks, running, started, started_mono
            if not started:
                started = True
                running = True
                started_mono = time.monotonic()
                label.config(text="Кликайте!")
                countdown()

            if running:
                clicks += 1
                clicks_label.config(text=f"Кликов: {clicks}")

        click_btn = self.create_button(frame, "КЛИК!", on_click, width=20,
                                       height=3, font=("Arial", 15, "bold"))
        click_btn.pack(pady=10)

        def cancel():
            nonlocal running
            running = False
            if after_id is not None:
                self.root.after_cancel(after_id)
            self.show_main_menu()

        self.create_button(frame, "Отмена", cancel).pack(pady=10)

    def play_guessnumber(self):
        if not self.require_server():
            return
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        game_id = self.get_game_id('guessnumber')
        if not game_id:
            self.show_main_menu()
            return

        started_mono = time.monotonic()
        secret = random.randint(1, 100)
        attempts = 0
        max_attempts = 10

        label = self.create_label(frame, f"Я загадал число от 1 до 100.\nУ тебя {max_attempts} попыток.",
                                  font=("Arial", 14))
        label.pack(pady=20)

        entry = self.create_entry(frame, width=10)
        entry.config(font=("Arial", 16))
        entry.pack(pady=10)

        result_label = self.create_label(frame, "", font=("Arial", 14))
        result_label.pack(pady=10)

        def check_guess():
            nonlocal attempts
            try:
                guess = int(entry.get())
            except ValueError:
                messagebox.showwarning("Ошибка", "Введите число.")
                return

            attempts += 1
            if guess == secret:
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono,
                    guess_attempts=attempts, result='win'
                )
                result_label.config(text=f"Угадал за {attempts} попыток!")
                entry.config(state=tk.DISABLED)
                btn.config(state=tk.DISABLED)
                messagebox.showinfo("Победа", f"Число было {secret}. Попыток: {attempts}")
                self.root.after(100, self.show_main_menu)
            elif attempts >= max_attempts:
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono,
                    guess_attempts=attempts, result='loss'
                )
                result_label.config(text=f"Проиграл. Число было {secret}.")
                entry.config(state=tk.DISABLED)
                btn.config(state=tk.DISABLED)
                messagebox.showinfo("Проигрыш", f"Число было {secret}.")
                self.root.after(100, self.show_main_menu)
            elif guess < secret:
                result_label.config(text=f"Больше. Попытка {attempts}/{max_attempts}")
            else:
                result_label.config(text=f"Меньше. Попытка {attempts}/{max_attempts}")

            entry.delete(0, tk.END)

        btn = self.create_button(frame, "Проверить", check_guess, width=20)
        btn.pack(pady=10)

        self.create_button(frame, "Отмена", self.show_main_menu).pack(pady=10)

    def play_tictactoe(self):
        if not self.require_server():
            return
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=20, pady=20)
        frame.pack(expand=True)

        game_id = self.get_game_id('tictactoe')
        if not game_id:
            self.show_main_menu()
            return

        started_mono = time.monotonic()
        board = [' '] * 9
        buttons = []

        def check_win(b, mark):
            wins = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
            return any(b[a] == b[b_] == b[c] == mark for a, b_, c in wins)

        def on_click(idx):
            if board[idx] != ' ' or buttons[idx]['state'] == tk.DISABLED:
                return

            board[idx] = 'X'
            buttons[idx].config(text='X', state=tk.DISABLED)

            if check_win(board, 'X'):
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono, result='win'
                )
                messagebox.showinfo("Победа", "Вы победили!")
                disable_all()
                self.root.after(100, self.show_main_menu)
                return

            if ' ' not in board:
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono, result='draw'
                )
                messagebox.showinfo("Ничья", "Ничья!")
                disable_all()
                self.root.after(100, self.show_main_menu)
                return

            empty = [i for i, x in enumerate(board) if x == ' ']
            bot_move = random.choice(empty)
            board[bot_move] = 'O'
            buttons[bot_move].config(text='O', state=tk.DISABLED)

            if check_win(board, 'O'):
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono, result='loss'
                )
                messagebox.showinfo("Проигрыш", "Компьютер победил.")
                disable_all()
                self.root.after(100, self.show_main_menu)
                return

            if ' ' not in board:
                self.save_match_result(
                    game_id, self.current_user["user_id"], started_mono, result='draw'
                )
                messagebox.showinfo("Ничья", "Ничья!")
                disable_all()
                self.root.after(100, self.show_main_menu)
                return

        def disable_all():
            for b in buttons:
                b.config(state=tk.DISABLED)

        grid_frame = tk.Frame(frame, bg=BG_COLOR)
        grid_frame.pack(pady=20)

        for i in range(9):
            btn = self.create_button(grid_frame, ' ', lambda idx=i: on_click(idx),
                                      width=10, height=3, font=("Arial", 20))
            btn.grid(row=i // 3, column=i % 3, padx=5, pady=5)
            buttons.append(btn)

        self.create_button(frame, "Отмена", self.show_main_menu).pack(pady=10)

    def _get_active_ban(self, cur, user_id):
        cur.execute("""
            SELECT ban_id, reason, ban_expires FROM Bans
            WHERE banned_user_id = %s
              AND (ban_expires IS NULL OR ban_expires > NOW())
            ORDER BY banned_at DESC LIMIT 1
        """, (user_id,))
        return cur.fetchone()

    def _prompt_ban_days(self, is_admin):
        if is_admin:
            return simpledialog.askinteger(
                "Срок бана",
                "На сколько дней забанить? (0 = навсегда)",
                minvalue=0
            )
        return simpledialog.askinteger(
            "Срок бана",
            "На сколько дней забанить? (максимум 7)",
            minvalue=1, maxvalue=7
        )

    def _apply_ban(self, cur, target_id, reason, days):
        if days == 0:
            cur.execute(
                "INSERT INTO Bans (banned_user_id, banned_by_user_id, reason, ban_expires) "
                "VALUES (%s, %s, %s, NULL)",
                (target_id, self.current_user["user_id"], reason)
            )
            cur.execute("DELETE FROM MatchStats WHERE user_id = %s", (target_id,))
            return None, "навсегда", True

        cur.execute(
            "INSERT INTO Bans (banned_user_id, banned_by_user_id, reason, ban_expires) "
            "VALUES (%s, %s, %s, NOW() + (%s || ' days')::interval)",
            (target_id, self.current_user["user_id"], reason, days)
        )
        return days, f"на {days} дн.", False

    def admin_ban(self):
        if not self.require_server():
            return
        is_admin = self.current_user["role"] == "admin"

        target = simpledialog.askstring("Бан", "Никнейм пользователя для бана:")
        if not target or not target.strip():
            return
        target = target.strip()

        cur = self.conn.cursor()
        try:
            cur.execute("""
                SELECT u.user_id, u.username, r.role_name FROM Users u
                JOIN Roles r ON u.role_id = r.role_id
                WHERE lower(u.username) = lower(%s)
            """, (target,))
            target_row = cur.fetchone()
            if not target_row:
                messagebox.showerror("Ошибка", f"Пользователь '{target}' не найден.")
                return

            target_id, target_name, target_role = target_row
            if target_id == self.current_user["user_id"]:
                messagebox.showwarning("Предупреждение", "Нельзя забанить самого себя.")
                return

            if not is_admin and target_role != "user":
                messagebox.showwarning(
                    "Предупреждение",
                    "Модератор может банить только пользователей с ролью 'user'."
                )
                return

            active_ban = self._get_active_ban(cur, target_id)
            if active_ban:
                expires_str = (
                    f"до {active_ban[2].strftime('%Y-%m-%d %H:%M')}"
                    if active_ban[2] else "НАВСЕГДА"
                )
                messagebox.showwarning(
                    "Предупреждение",
                    f"Пользователь '{target_name}' уже забанен ({expires_str}).\n"
                    f"Причина: {active_ban[1]}\n\n"
                    "Чтобы изменить срок, сначала разбаньте его в панели банов."
                )
                return

            reason = simpledialog.askstring("Бан", "Причина бана:")
            if not reason or not reason.strip():
                messagebox.showwarning("Предупреждение", "Причина обязательна.")
                return
            reason = reason.strip()

            days = self._prompt_ban_days(is_admin)
            if days is None:
                return

            if days == 0:
                confirm = messagebox.askyesno(
                    "Подтверждение",
                    f"Забанить '{target_name}' НАВСЕГДА?\n"
                    "Вся статистика игрока (PB, W/L/D) будет удалена безвозвратно."
                )
                if not confirm:
                    return

            _, expires_text, stats_wiped = self._apply_ban(cur, target_id, reason, days)

            self.conn.commit()
            msg = f"Пользователь '{target_name}' забанен ({expires_text})."
            if stats_wiped:
                msg += " Статистика затёрта."
            messagebox.showinfo("Успех", msg)
        except IntegrityError as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"{e}")
        except psycopg2.Error as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"{e}")
        finally:
            cur.close()

    def show_bans_panel(self):
        if not self.require_server():
            return
        self.clear_frame()
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        is_admin = self.current_user["role"] == "admin"

        self.create_label(frame, "Активные баны", font=("Arial", 16, "bold")).pack(pady=10)

        columns = ("BanID", "Забанен", "Кем забанен", "Причина", "Истекает")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=15)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150)
        tree.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def load_bans():
            for item in tree.get_children():
                tree.delete(item)

            cur = self.conn.cursor()
            try:
                if is_admin:
                    cur.execute("""
                        SELECT b.ban_id, u1.username, u2.username, b.reason, b.ban_expires
                        FROM Bans b
                        JOIN Users u1 ON b.banned_user_id = u1.user_id
                        LEFT JOIN Users u2 ON b.banned_by_user_id = u2.user_id
                        WHERE b.ban_expires IS NULL OR b.ban_expires > NOW()
                        ORDER BY b.banned_at DESC
                    """)
                else:
                    cur.execute("""
                        SELECT b.ban_id, u1.username, u2.username, b.reason, b.ban_expires
                        FROM Bans b
                        JOIN Users u1 ON b.banned_user_id = u1.user_id
                        LEFT JOIN Users u2 ON b.banned_by_user_id = u2.user_id
                        WHERE (b.ban_expires IS NULL OR b.ban_expires > NOW())
                          AND b.banned_by_user_id = %s
                        ORDER BY b.banned_at DESC
                    """, (self.current_user["user_id"],))
                rows = cur.fetchall()
                for ban_id, banned, banned_by, reason, expires in rows:
                    expires_text = expires.strftime('%Y-%m-%d %H:%M') if expires else "НАВСЕГДА"
                    tree.insert("", tk.END, values=(ban_id, banned, banned_by or "-", reason, expires_text))
            except psycopg2.Error as e:
                messagebox.showerror("Ошибка", f"{e}")
            finally:
                cur.close()

        def do_unban():
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("Предупреждение", "Выберите бан в списке.")
                return

            ban_id = tree.item(selected[0])['values'][0]

            cur = self.conn.cursor()
            try:
                if is_admin:
                    cur.execute("""
                        UPDATE Bans SET ban_expires = NOW()
                        WHERE banned_user_id = (
                            SELECT banned_user_id FROM Bans WHERE ban_id = %s
                        )
                          AND (ban_expires IS NULL OR ban_expires > NOW())
                    """, (ban_id,))
                else:
                    cur.execute(
                        "UPDATE Bans SET ban_expires = NOW() WHERE ban_id = %s AND banned_by_user_id = %s",
                        (ban_id, self.current_user["user_id"])
                    )
                    if cur.rowcount == 0:
                        self.conn.rollback()
                        messagebox.showwarning(
                            "Предупреждение",
                            "Вы можете разбанивать только тех, кого забанили сами."
                        )
                        return

                self.conn.commit()
                messagebox.showinfo("Успех", "Пользователь разбанен.")
                load_bans()
            except psycopg2.Error as e:
                self.conn.rollback()
                messagebox.showerror("Ошибка", f"{e}")
            finally:
                cur.close()

        btn_frame = tk.Frame(frame, bg=BG_COLOR)
        btn_frame.pack(pady=10)
        self.create_button(btn_frame, "Разбанить выбранного", do_unban, width=22).pack(side=tk.LEFT, padx=5)
        self.create_button(btn_frame, "Обновить", load_bans, width=15).pack(side=tk.LEFT, padx=5)

        load_bans()

        self.create_button(frame, "Назад", self.show_main_menu).pack(pady=10)

    def admin_promote(self):
        if not self.require_server():
            return
        target = simpledialog.askstring("Повышение", "Никнейм пользователя для выдачи мода:")
        if not target or not target.strip():
            return
        target = target.strip()

        cur = self.conn.cursor()
        try:
            cur.execute(
                "SELECT user_id, username FROM Users WHERE lower(username) = lower(%s)",
                (target,)
            )
            target_row = cur.fetchone()
            if not target_row:
                messagebox.showerror("Ошибка", f"Пользователь '{target}' не найден.")
                return
            target_id, target_name = target_row

            cur.execute("SELECT role_id FROM Roles WHERE role_name = 'mod'")
            mod_role = cur.fetchone()
            if not mod_role:
                messagebox.showerror("Ошибка", "Роль 'mod' не найдена в БД.")
                return

            cur.execute(
                "UPDATE Users SET role_id = %s WHERE user_id = %s",
                (mod_role[0], target_id)
            )
            self.conn.commit()
            if cur.rowcount == 0:
                messagebox.showwarning("Предупреждение", f"Пользователь '{target_name}' не обновлён.")
            else:
                messagebox.showinfo("Успех", f"Пользователю '{target_name}' выдана роль 'mod'.")
        except psycopg2.Error as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"{e}")
        finally:
            cur.close()

    def admin_toggle_server(self):
        win = tk.Toplevel(self.root)
        win.title("Сервера")
        win.configure(bg=BG_COLOR)
        win.geometry("700x470")
        win.transient(self.root)

        frame = tk.Frame(win, bg=BG_COLOR, padx=16, pady=14)
        frame.pack(fill=tk.BOTH, expand=True)

        self.create_label(frame, "Серверы по регионам",
                          font=("Arial", 15, "bold")).pack(anchor="w")
        self.create_label(
            frame,
            "Выберите сервер в таблице и задайте статус. Отключение сервера "
            "блокирует вход игроков его региона.",
            font=("Arial", 10), fg=MUTED_FG,
            wraplength=640, justify="left").pack(anchor="w", pady=(2, 8))

        own_label = self.create_label(frame, "", font=("Arial", 10), fg=ACCENT_HOVER)
        own_label.pack(anchor="w", pady=(0, 10))

        status_names = {
            "online": "ОНЛАЙН",
            "offline": "ОТКЛЮЧЁН",
            "maintenance": "ТЕХОБСЛУЖИВАНИЕ",
        }

        table_frame = tk.Frame(frame, bg=BG_COLOR)
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("Регион", "IP-адрес", "Порт", "Статус")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        col_widths = {"Регион": 180, "IP-адрес": 160, "Порт": 80, "Статус": 200}
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=col_widths[col], anchor="center")
        tree.column("Регион", anchor="w")
        tree.tag_configure("online", foreground=SUCCESS_COLOR)
        tree.tag_configure("offline", foreground=DANGER_COLOR)
        tree.tag_configure("maintenance", foreground=WARNING_COLOR)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list(select_id=None):
            if select_id is None:
                selection = tree.selection()
                select_id = selection[0] if selection else None

            for item in tree.get_children():
                tree.delete(item)

            cur = self.conn.cursor()
            try:
                cur.execute("""
                    SELECT srv.server_id, r.region_name,
                           host(srv.ip_address), srv.port, srv.status
                    FROM Servers srv
                    JOIN Regions r ON r.region_id = srv.region_id
                    ORDER BY r.region_name
                """)
                rows = cur.fetchall()
            except psycopg2.Error as e:
                messagebox.showerror("Ошибка", f"{e}", parent=win)
                return
            finally:
                cur.close()

            for server_id, region_name, ip, port, status in rows:
                tree.insert("", tk.END, iid=str(server_id),
                            values=(region_name, ip, port,
                                    status_names.get(status, status.upper())),
                            tags=(status,))

            if select_id and select_id in tree.get_children():
                tree.selection_set(select_id)
                tree.see(select_id)

            own = self.current_server()
            if own:
                own_label.config(
                    text=f"Ваш сервер: {own[0]} — "
                         f"{status_names.get(own[1], own[1].upper())}"
                )
            elif not rows:
                own_label.config(text="В БД нет серверов — переключать нечего.")
            else:
                own_label.config(text="Ваш сервер не определён")

        def set_status(new_status):
            selection = tree.selection()
            if not selection:
                messagebox.showwarning(
                    "Серверы", "Сначала выберите сервер в таблице.", parent=win)
                return

            server_id = int(selection[0])
            cur = self.conn.cursor()
            try:
                cur.execute("UPDATE Servers SET status = %s WHERE server_id = %s",
                            (new_status, server_id))
                self.conn.commit()
            except psycopg2.Error as e:
                self.conn.rollback()
                messagebox.showerror("Ошибка", f"{e}", parent=win)
                return
            finally:
                cur.close()

            refresh_list(str(server_id))

        refresh_list()

        actions = tk.Frame(frame, bg=BG_COLOR)
        actions.pack(fill=tk.X, pady=(10, 0))
        self.create_button(actions, "Включить",
                           lambda: set_status("online"),
                           width=13).pack(side=tk.LEFT, padx=(0, 8))
        self.create_button(actions, "Отключить",
                           lambda: set_status("offline"),
                           width=13).pack(side=tk.LEFT, padx=(0, 8))
        self.create_button(actions, "Техобслуживание",
                           lambda: set_status("maintenance"),
                           width=18).pack(side=tk.LEFT)

        def close_servers():
            win.destroy()
            if self.current_user:
                self.show_main_menu()

        win.protocol("WM_DELETE_WINDOW", close_servers)
        self.create_button(actions, "Закрыть", close_servers,
                           width=12).pack(side=tk.RIGHT)

    def admin_wipe_stats(self):
        if not self.require_server():
            return
        target = simpledialog.askstring("Затереть статистику", "Никнейм игрока:")
        if not target or not target.strip():
            return
        target = target.strip()

        cur = self.conn.cursor()
        try:
            cur.execute("""
                SELECT u.user_id, u.username, r.role_name FROM Users u
                JOIN Roles r ON u.role_id = r.role_id
                WHERE lower(u.username) = lower(%s)
            """, (target,))
            row = cur.fetchone()
            if not row:
                messagebox.showerror("Ошибка", f"Игрок '{target}' не найден.")
                return

            target_id, target_name, target_role = row

            if target_role == "admin":
                messagebox.showwarning("Предупреждение", "Нельзя затереть статистику администратора.")
                return

            confirm = messagebox.askyesno(
                "Подтверждение",
                f"Затереть всю статистику игрока '{target_name}'?\n"
                f"История матчей и сессий останется, но результаты (PB, W/L/D) будут удалены безвозвратно."
            )
            if not confirm:
                return

            cur.execute("DELETE FROM MatchStats WHERE user_id = %s", (target_id,))
            deleted = cur.rowcount
            self.conn.commit()
            messagebox.showinfo("Успех", f"Статистика игрока '{target_name}' затёрта ({deleted} записей удалено).")

        except psycopg2.Error as e:
            self.conn.rollback()
            messagebox.showerror("Ошибка", f"{e}")
        finally:
            cur.close()


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
