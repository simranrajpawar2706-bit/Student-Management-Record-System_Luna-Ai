"""Luna AI University - Student Record Management System (Tkinter + SQLite)

Run:  python main.py
First launch asks you to create the administrator account.
"""
import hashlib
import hmac
import os
import re
import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "students.db")
COURSES = ["B.Tech AIML", "B.Tech DS", "BBA", "MBA Finance"]
ROLES = ["Staff", "Admin"]
EMAIL_RE = re.compile(r"^[\w\.\+\-]+@[\w\-]+\.[\w\.\-]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")
AT_RISK_SQL = "attendance < 75 OR pending_assignments > 1"

# ---------- Look & feel ----------
SIDEBAR = "#12122b"
SIDEBAR_ACTIVE = "#5058e8"
BG = "#f2f3f8"
CARD = "#ffffff"
BORDER = "#dfe1f0"
TEXT = "#1c1e35"
MUTED = "#6b6f8d"
PRIMARY = "#5058e8"
GREEN = "#1e8e4a"
RED = "#dc2f2f"
AMBER = "#e8890c"
FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI", 10, "bold")


# ================= Database & security =================
def db(sql, params=()):
    conn = sqlite3.connect(DB_NAME)
    try:
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


STUDENT_COLS = ["roll_no", "name", "course", "year", "email", "phone",
                "attendance", "pending_assignments"]
USER_COLS = ["username", "password_hash", "role", "created_on"]


def _backup_name(table):
    return f"{table}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def init_db():
    """Create tables. If an older app left a table with a different layout in
    students.db, keep it as a backup table and migrate what can be migrated."""
    s_cols = [r[1] for r in db("PRAGMA table_info(students)")]
    old_students = None
    if s_cols and s_cols != STUDENT_COLS:
        old_students = _backup_name("students")
        db(f"ALTER TABLE students RENAME TO {old_students}")
    u_cols = [r[1] for r in db("PRAGMA table_info(users)")]
    if u_cols and u_cols != USER_COLS:
        db(f"ALTER TABLE users RENAME TO {_backup_name('users')}")

    db("""CREATE TABLE IF NOT EXISTS students (
            roll_no TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            course TEXT NOT NULL,
            year INTEGER NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            attendance REAL NOT NULL,
            pending_assignments INTEGER NOT NULL)""")
    db("""CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            created_on TEXT NOT NULL)""")

    if old_students and {"roll_no", "name"} <= set(s_cols):
        has = set(s_cols)

        def pick(col, default):
            return f"COALESCE({col}, {default})" if col in has else default

        # attendance/pending did not exist before: 100 / 0 are neutral placeholders
        att = pick("attendance", "100.0")
        pend = pick("pending_assignments", "0")
        db(f"""INSERT OR IGNORE INTO students
               SELECT CAST(roll_no AS TEXT), name, {pick('course', "''")},
                      {pick('year', '2025')}, {pick('email', "''")}, {pick('phone', "''")},
                      {att}, {pend}
               FROM {old_students}""")


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + "$" + digest.hex()


def verify_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except ValueError:
        return False


def check_username(name):
    if not USERNAME_RE.match(name):
        return "Username must be 3-30 characters: letters, numbers, dot or underscore."
    return None


def check_password(pw):
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must be at least 8 characters with a letter and a number."
    return None


def today():
    return datetime.now().strftime("%d %b %Y")


# ================= UI helpers =================
def flat_btn(parent, text, cmd, bg, fg="white"):
    return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=bg,
                     activeforeground=fg, relief="flat", bd=0, cursor="hand2",
                     font=FONT_B, padx=18, pady=9)


def labeled_entry(parent, label, var, show="", bg=CARD):
    box = tk.Frame(parent, bg=bg)
    tk.Label(box, text=label, bg=bg, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w")
    entry = tk.Entry(box, textvariable=var, show=show, relief="flat", bg="#f7f7ff", fg=TEXT,
                     font=FONT, highlightthickness=1, highlightbackground=BORDER,
                     highlightcolor=PRIMARY, insertbackground=TEXT)
    entry.pack(fill="x", ipady=7, pady=(4, 0))
    return box, entry


def labeled_combo(parent, label, var, values, bg=CARD):
    box = tk.Frame(parent, bg=bg)
    tk.Label(box, text=label, bg=bg, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(anchor="w")
    combo = ttk.Combobox(box, textvariable=var, values=values, state="readonly", font=FONT)
    combo.pack(fill="x", ipady=4, pady=(4, 0))
    return box, combo


def card(parent):
    return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER)


def make_tree(parent, cols, heads, widths, height=8):
    frame = tk.Frame(parent, bg=CARD)
    tree = ttk.Treeview(frame, columns=cols, show="headings", height=height)
    for c, h, w in zip(cols, heads, widths):
        tree.heading(c, text=h, anchor="w")
        tree.column(c, width=w, anchor="w")
    bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    tree.tag_configure("low_att", background="#ffd9d9")
    tree.tag_configure("not_sub", background="#ffecd1")
    tree.tag_configure("both", background="#ffb8b8")
    tree.tag_configure("odd", background="#f7f7ff")
    return frame, tree


def style_ttk(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview", rowheight=36, font=FONT, background=CARD, fieldbackground=CARD,
                    foreground=TEXT, borderwidth=0)
    style.configure("Treeview.Heading", font=FONT_B, background="#ecedfb", foreground=MUTED,
                    relief="flat", padding=(8, 10))
    style.map("Treeview", background=[("selected", "#c9ccff")], foreground=[("selected", TEXT)])
    style.map("Treeview.Heading", background=[("active", "#e2e4fa")])
    style.configure("TCombobox", padding=6, fieldbackground="#f7f7ff", background="#e4e6fa",
                    arrowcolor=PRIMARY, bordercolor=BORDER)
    style.map("TCombobox", fieldbackground=[("readonly", "#f7f7ff")],
              selectbackground=[("readonly", "#f7f7ff")], selectforeground=[("readonly", TEXT)])
    # Tk 8.6.9 bug: tag colours ignored unless the default map is filtered
    for opt in ("foreground", "background"):
        fixed = [e for e in style.map("Treeview", query_opt=opt) if e[:2] != ("!disabled", "!selected")]
        style.map("Treeview", **{opt: fixed})


# ================= Application shell =================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("LUNA AI UNIVERSITY · Student Record Management System")
        self.geometry("1360x800")
        self.minsize(1100, 700)
        self.configure(bg=BG)
        style_ttk(self)
        self.user = None
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.show_login()

    def _swap(self, frame_cls):
        frame = frame_cls(self)  # build first: if it fails, the old screen stays
        for w in self.container.winfo_children():
            if w is not frame:
                w.destroy()
        frame.pack(fill="both", expand=True)
        return frame

    def report_callback_exception(self, exc, val, tb):
        import traceback
        traceback.print_exception(exc, val, tb)
        messagebox.showerror("Something went wrong", f"{exc.__name__}: {val}")

    def show_login(self):
        self.user = None
        self._swap(LoginFrame)

    def show_main(self, user):
        self.user = user
        self._swap(MainFrame)


# ================= Login =================
class LoginFrame(tk.Frame):
    def __init__(self, app):
        super().__init__(app.container, bg=BG)
        self.app = app
        self.setup_mode = db("SELECT COUNT(*) FROM users")[0][0] == 0

        left = tk.Canvas(self, bg=SIDEBAR, width=480, highlightthickness=0)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        def draw_left(event=None):
            h = max(left.winfo_height(), 600)
            left.delete("all")
            # soft decorative circles
            left.create_oval(250, -190, 740, 290, fill="#1a1a45", outline="")
            left.create_oval(-190, h - 280, 340, h + 250, fill="#1d1d4a", outline="")
            left.create_text(56, 190, text="🎓", fill="white", anchor="w", font=("Segoe UI Emoji", 30))
            left.create_text(56, 262, text="LUNA AI", fill="white", anchor="w", font=("Segoe UI", 30, "bold"))
            left.create_text(56, 318, text="UNIVERSITY", fill="white", anchor="w", font=("Segoe UI", 30, "bold"))
            left.create_text(56, 378, text="Student Record Management System", fill="#b9bbe0",
                             anchor="w", font=("Segoe UI", 12))
            for i, line in enumerate(("Track attendance and assignments",
                                      "Colour-coded alerts for at-risk students",
                                      "Role-based access for authorised staff")):
                y = 468 + i * 40
                left.create_text(56, y, text="✓", fill="white", anchor="w", font=("Segoe UI", 11))
                left.create_text(88, y, text=line, fill="#dcdcf5", anchor="w", font=("Segoe UI", 11))
            left.create_text(56, h - 50, text="Authorised staff only. Access is granted by the\nadministrator.",
                             fill="#8b8eb8", anchor="w", font=("Segoe UI", 9))

        left.bind("<Configure>", draw_left)

        right = tk.Frame(self, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        edge = tk.Frame(right, bg=BORDER)
        edge.place(relx=0.5, rely=0.5, anchor="center", width=472)
        box = tk.Frame(edge, bg=CARD)
        box.pack(fill="both", padx=1, pady=1)
        pad = tk.Frame(box, bg=CARD)
        pad.pack(fill="both", padx=40, pady=38)

        title = "Set up administrator" if self.setup_mode else "Welcome back"
        sub = ("Create the first account. It will have admin access." if self.setup_mode
               else "Sign in to continue to the dashboard.")
        tk.Label(pad, text=title, bg=CARD, fg=TEXT, font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(pad, text=sub, bg=CARD, fg=MUTED, font=FONT).pack(anchor="w", pady=(4, 18))

        self.user_var, self.pass_var = tk.StringVar(), tk.StringVar()
        ub, self.user_entry = labeled_entry(pad, "Username", self.user_var)
        ub.pack(fill="x")
        pb, self.pass_entry = labeled_entry(pad, "Password", self.pass_var, show="•")
        pb.pack(fill="x", pady=(12, 0))
        self.show_var = tk.BooleanVar()
        tk.Checkbutton(pad, text="Show password", variable=self.show_var, bg=CARD, fg=MUTED,
                       activebackground=CARD, font=("Segoe UI", 9), bd=0, highlightthickness=0,
                       command=lambda: self.pass_entry.config(
                           show="" if self.show_var.get() else "•")).pack(anchor="w", pady=(8, 10))
        flat_btn(pad, "Create account" if self.setup_mode else "Sign in", self.submit,
                 PRIMARY).pack(fill="x", ipady=3)
        note = ("Password: at least 8 characters with a letter and a number." if self.setup_mode
                else "Forgot your password? Ask the administrator to reset it.")
        tk.Label(pad, text=note, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(pady=(16, 0))

        self.user_entry.focus_set()
        self.app.bind("<Return>", lambda e: self.submit())

    def destroy(self):
        self.app.unbind("<Return>")
        super().destroy()

    def submit(self):
        u, p = self.user_var.get().strip(), self.pass_var.get()
        if self.setup_mode:
            err = check_username(u) or check_password(p)
            if err:
                messagebox.showerror("Cannot create account", err)
                return
            db("INSERT INTO users VALUES (?,?,?,?)", (u, hash_password(p), "Admin", today()))
            self.app.show_main({"username": u, "role": "Admin"})
            return
        rows = db("SELECT username, password_hash, role FROM users WHERE username=?", (u,))
        if not rows or not verify_password(p, rows[0][1]):
            messagebox.showerror("Sign in failed", "Incorrect username or password.")
            self.pass_var.set("")
            return
        self.app.show_main({"username": rows[0][0], "role": rows[0][2]})


# ================= Main layout =================
class MainFrame(tk.Frame):
    def __init__(self, app):
        super().__init__(app.container, bg=BG)
        self.app = app
        self.is_admin = app.user["role"] == "Admin"

        self.sidebar = tk.Frame(self, bg=SIDEBAR, width=300)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        head = tk.Frame(self.sidebar, bg=SIDEBAR)
        head.pack(fill="x", padx=26, pady=(34, 22))
        tk.Label(head, text="🎓", bg=SIDEBAR, fg="white", font=("Segoe UI Emoji", 18)).pack(side="left")
        tk.Label(head, text="LUNA AI\nUNIVERSITY", bg=SIDEBAR, fg="white", justify="left",
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=14)
        tk.Frame(self.sidebar, bg="#24244a", height=1).pack(fill="x", padx=26, pady=(0, 18))

        self.nav = {}
        self.badge = None
        self.add_nav("dashboard", "⌂", "Dashboard")
        self.add_nav("records", "▤", "Student records")
        if self.is_admin:
            self.add_nav("users", "👤", "Users")

        foot = tk.Frame(self.sidebar, bg=SIDEBAR)
        foot.pack(side="bottom", fill="x", padx=26, pady=26)
        tk.Label(foot, text=f"{app.user['username']}  ·  {app.user['role']}", bg=SIDEBAR,
                 fg="#b9bbe0", font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 10))
        flat_btn(foot, "Sign out", app.show_login, "#24244a").pack(fill="x")

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="left", fill="both", expand=True, padx=40, pady=30)
        self.pages = {"dashboard": DashboardPage(self), "records": RecordsPage(self)}
        if self.is_admin:
            self.pages["users"] = UsersPage(self)
        self.current = None
        self.show_page("dashboard")

    def add_nav(self, key, icon, text):
        row = tk.Frame(self.sidebar, bg=SIDEBAR, cursor="hand2")
        row.pack(fill="x", padx=14, pady=3)
        ic = tk.Label(row, text=icon, bg=SIDEBAR, fg="#c9caee", font=("Segoe UI Emoji", 12), width=2)
        ic.pack(side="left", padx=(14, 10), pady=12)
        tx = tk.Label(row, text=text, bg=SIDEBAR, fg="#c9caee", font=("Segoe UI", 11))
        tx.pack(side="left")
        if key == "records":
            self.badge = tk.Label(row, text="0", bg="#ef4444", fg="white", padx=8,
                                  font=("Segoe UI", 9, "bold"))
            self.badge_row = row
        for w in (row, ic, tx):
            w.bind("<Button-1>", lambda e, k=key: self.show_page(k))
        self.nav[key] = (row, ic, tx)

    def show_page(self, key):
        if self.current:
            self.pages[self.current].pack_forget()
        self.current = key
        self.pages[key].pack(fill="both", expand=True)
        self.pages[key].refresh()
        for k, widgets in self.nav.items():
            colour = SIDEBAR_ACTIVE if k == key else SIDEBAR
            for w in widgets:
                w.config(bg=colour)
            widgets[2].config(fg="white" if k == key else "#c9caee")
        self.refresh_badge()

    def refresh_badge(self):
        count = db(f"SELECT COUNT(*) FROM students WHERE {AT_RISK_SQL}")[0][0]
        if count:
            self.badge.config(text=str(count), bg="#ef4444")
            self.badge.pack(side="right", padx=(0, 14), in_=self.badge_row)
        else:
            self.badge.pack_forget()


class Page(tk.Frame):
    def __init__(self, main, title, subtitle):
        super().__init__(main.content, bg=BG)
        self.main = main
        self.app = main.app
        tk.Label(self, text=title, font=("Segoe UI", 26, "bold"), bg=BG, fg=TEXT).pack(anchor="w")
        tk.Label(self, text=subtitle, font=("Segoe UI", 11), bg=BG, fg=MUTED).pack(
            anchor="w", pady=(2, 16))

    def refresh(self):
        pass


# ================= Dashboard =================
class DashboardPage(Page):
    def __init__(self, main):
        super().__init__(main, "Dashboard",
                         f"Welcome, {main.app.user['username']}. Here is how your students are doing.")
        row = tk.Frame(self, bg=BG)
        row.pack(fill="x")
        self.vars = {}
        specs = [("total", "Total students", PRIMARY), ("low", "Low attendance (<75%)", RED),
                 ("pend", "Assignments not submitted (>1)", AMBER),
                 ("risk", "Students at risk", "#7a3fd1")]
        for i, (key, title, colour) in enumerate(specs):
            row.columnconfigure(i, weight=1, uniform="c")
            c = card(row)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            tk.Frame(c, bg=colour, width=5).pack(side="left", fill="y")
            inner = tk.Frame(c, bg=CARD)
            inner.pack(side="left", padx=18, pady=16, fill="x")
            self.vars[key] = tk.StringVar(value="0")
            tk.Label(inner, textvariable=self.vars[key], bg=CARD, fg=TEXT,
                     font=("Segoe UI", 26, "bold")).pack(anchor="w")
            tk.Label(inner, text=title, bg=CARD, fg=MUTED, font=("Segoe UI", 9),
                     justify="left").pack(anchor="w")

        lower = tk.Frame(self, bg=BG)
        lower.pack(fill="both", expand=True, pady=(18, 0))
        lower.columnconfigure(0, weight=5)
        lower.columnconfigure(1, weight=3)
        lower.rowconfigure(0, weight=1)

        left = card(lower)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(left, text="Students needing attention", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=20, pady=(16, 8))
        frame, self.tree = make_tree(
            left, ("roll", "name", "att", "pend", "why"),
            ("Roll", "Name", "Attend.", "Pend.", "Reason"), (56, 90, 66, 66, 100))
        frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        right = card(lower)
        right.grid(row=0, column=1, sticky="nsew")
        tk.Label(right, text="Students by course", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=20, pady=(16, 8))
        self.bars = tk.Frame(right, bg=CARD)
        self.bars.pack(fill="x", padx=20)

    def refresh(self):
        rows = db("SELECT attendance, pending_assignments FROM students")
        low = sum(1 for a, _ in rows if a < 75)
        pend = sum(1 for _, p in rows if p > 1)
        risk = sum(1 for a, p in rows if a < 75 or p > 1)
        for k, v in zip(("total", "low", "pend", "risk"), (len(rows), low, pend, risk)):
            self.vars[k].set(str(v))

        self.tree.delete(*self.tree.get_children())
        for r in db(f"SELECT roll_no, name, attendance, pending_assignments FROM students "
                    f"WHERE {AT_RISK_SQL} ORDER BY attendance LIMIT 50"):
            l, n = r[2] < 75, r[3] > 1
            why = "Both" if l and n else "Attendance" if l else "Assignments"
            self.tree.insert("", "end", iid=r[0], values=(r[0], r[1], f"{r[2]:g}%", r[3], why),
                             tags=("both" if l and n else "low_att" if l else "not_sub",))

        for w in self.bars.winfo_children():
            w.destroy()
        counts = dict(db("SELECT course, COUNT(*) FROM students GROUP BY course"))
        biggest = max(counts.values(), default=1)
        for course in COURSES:
            n = counts.get(course, 0)
            line = tk.Frame(self.bars, bg=CARD)
            line.pack(fill="x", pady=7)
            tk.Label(line, text=course, bg=CARD, fg=TEXT, font=FONT, width=13, anchor="w").pack(side="left")
            cv = tk.Canvas(line, height=12, bg="#eceefb", highlightthickness=0)
            cv.pack(side="left", fill="x", expand=True, padx=8)
            cv.bind("<Configure>", lambda e, c=cv, n=n: (
                c.delete("bar"),
                c.create_rectangle(0, 0, e.width * n / biggest, 12, fill=PRIMARY, width=0, tags="bar")))
            tk.Label(line, text=str(n), bg=CARD, fg=MUTED, font=FONT_B, width=3).pack(side="left")


# ================= Student records =================
class RecordsPage(Page):
    KEYS = ["roll", "name", "course", "year", "email", "phone", "att", "pend"]

    def __init__(self, main):
        super().__init__(main, "Student records",
                         "Rows turn red for attendance below 75% and orange for more than 1 pending assignment.")
        self.selected = None
        self.vars = {k: tk.StringVar() for k in self.KEYS}

        form = card(self)
        form.pack(fill="x")
        inner = tk.Frame(form, bg=CARD)
        inner.pack(fill="x", padx=24, pady=18)
        tk.Label(inner, text="Student details", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))
        labels = ["Roll no", "Name", "Course", "Year", "Email", "Phone (10 digits)",
                  "Attendance %", "Pending assignments"]
        for i, (k, label) in enumerate(zip(self.KEYS, labels)):
            r, c = divmod(i, 4)
            inner.columnconfigure(c, weight=1, uniform="f")
            if k == "course":
                box, _ = labeled_combo(inner, label, self.vars[k], COURSES)
            else:
                box, _ = labeled_entry(inner, label, self.vars[k])
            box.grid(row=r + 1, column=c, sticky="ew", padx=(0 if c == 0 else 14, 0), pady=(0, 10))
        btns = tk.Frame(inner, bg=CARD)
        btns.grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))
        flat_btn(btns, "+  Add", self.add, PRIMARY).pack(side="left", padx=(0, 10))
        flat_btn(btns, "Update", self.update, "#1c7ed6").pack(side="left", padx=(0, 10))
        if main.is_admin:
            flat_btn(btns, "Delete", self.delete, RED).pack(side="left", padx=(0, 10))
        flat_btn(btns, "Clear form", self.clear, "#eceefb", fg=PRIMARY).pack(side="left")

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", pady=(16, 8))
        tk.Label(bar, text="Search roll no. or name", bg=BG, fg=TEXT, font=FONT_B).pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *a: self.load())
        e = tk.Entry(bar, textvariable=self.search, relief="flat", bg=CARD, font=FONT, width=30,
                     highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY)
        e.pack(side="left", padx=10, ipady=6)
        self.filter = tk.StringVar(value="All students")
        cb = ttk.Combobox(bar, textvariable=self.filter, state="readonly", width=20,
                          values=["All students", "At risk", "Low attendance", "Assignments pending"])
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.load())

        holder = card(self)
        holder.pack(fill="both", expand=True)
        frame, self.tree = make_tree(
            holder, ("roll", "name", "course", "year", "email", "phone", "att", "pend", "low", "nosub"),
            ("Roll no", "Name", "Course", "Year", "Email", "Phone", "Attendance", "Pending",
             "Low attendance", "Not submitted"),
            (66, 110, 96, 48, 150, 92, 86, 62, 96, 96), height=7)
        frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def refresh(self):
        self.load()

    # ---- data ----
    def load(self):
        self.tree.delete(*self.tree.get_children())
        sql, args = "SELECT * FROM students", []
        where = []
        q = self.search.get().strip()
        if q:
            where.append("(roll_no LIKE ? OR name LIKE ?)")
            args += [f"%{q}%", f"%{q}%"]
        flt = self.filter.get()
        if flt == "At risk":
            where.append(f"({AT_RISK_SQL})")
        elif flt == "Low attendance":
            where.append("attendance < 75")
        elif flt == "Assignments pending":
            where.append("pending_assignments > 1")
        if where:
            sql += " WHERE " + " AND ".join(where)
        for r in db(sql + " ORDER BY roll_no", args):
            low, nosub = r[6] < 75, r[7] > 1
            tag = "both" if low and nosub else "low_att" if low else "not_sub" if nosub else ""
            self.tree.insert("", "end", iid=r[0], tags=(tag,) if tag else (),
                             values=(r[0], r[1], r[2], r[3], r[4], r[5], f"{r[6]:g}%", r[7],
                                     "Yes" if low else "No", "Yes" if nosub else "No"))
        self.main.refresh_badge()

    def validate(self):
        v = {k: x.get().strip() for k, x in self.vars.items()}
        if not all(v.values()):
            return self.fail("All fields are required.")
        if not v["year"].isdigit() or int(v["year"]) < 2000:
            return self.fail("Year must be a number from 2000 onwards.")
        if not EMAIL_RE.match(v["email"]):
            return self.fail("Enter a valid email address.")
        if not (v["phone"].isdigit() and len(v["phone"]) == 10):
            return self.fail("Phone number must be exactly 10 digits.")
        try:
            att = float(v["att"])
            if not 0 <= att <= 100:
                raise ValueError
        except ValueError:
            return self.fail("Attendance must be between 0 and 100.")
        if not v["pend"].isdigit():
            return self.fail("Pending assignments must be a whole number.")
        return (v["roll"], v["name"], v["course"], int(v["year"]), v["email"],
                v["phone"], att, int(v["pend"]))

    @staticmethod
    def fail(msg):
        messagebox.showerror("Check the form", msg)
        return None

    def add(self):
        data = self.validate()
        if not data:
            return
        try:
            db("INSERT INTO students VALUES (?,?,?,?,?,?,?,?)", data)
        except sqlite3.IntegrityError:
            self.fail("A student with this roll no already exists.")
            return
        self.clear()
        self.load()

    def update(self):
        if not self.selected:
            messagebox.showinfo("Select a student", "Select a student from the table first.")
            return
        data = self.validate()
        if not data:
            return
        try:
            db("""UPDATE students SET roll_no=?, name=?, course=?, year=?, email=?, phone=?,
                  attendance=?, pending_assignments=? WHERE roll_no=?""", data + (self.selected,))
        except sqlite3.IntegrityError:
            self.fail("That roll no is already used by another student.")
            return
        self.clear()
        self.load()

    def delete(self):
        if not self.selected:
            messagebox.showinfo("Select a student", "Select a student from the table first.")
            return
        if messagebox.askyesno("Delete student", f"Delete the record for {self.selected}?"):
            db("DELETE FROM students WHERE roll_no=?", (self.selected,))
            self.clear()
            self.load()

    def clear(self):
        for v in self.vars.values():
            v.set("")
        self.selected = None
        self.tree.selection_remove(self.tree.selection())

    def on_select(self, _e):
        sel = self.tree.selection()
        if not sel:
            return
        r = db("SELECT * FROM students WHERE roll_no=?", (sel[0],))
        if not r:
            return
        self.selected = r[0][0]
        for k, val in zip(self.KEYS, r[0]):
            self.vars[k].set(f"{val:g}" if isinstance(val, float) else str(val))


# ================= Users (admin only) =================
class UsersPage(Page):
    def __init__(self, main):
        super().__init__(main, "Users",
                         "Only people listed here can sign in. Add, reset or remove access.")
        self.selected = None
        self.u, self.p, self.r = tk.StringVar(), tk.StringVar(), tk.StringVar(value="Staff")

        form = card(self)
        form.pack(fill="x")
        inner = tk.Frame(form, bg=CARD)
        inner.pack(fill="x", padx=26, pady=22)
        tk.Label(inner, text="Account details", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        for c in range(3):
            inner.columnconfigure(c, weight=1, uniform="u")
        b, _ = labeled_entry(inner, "Username", self.u)
        b.grid(row=1, column=0, sticky="ew", padx=(0, 16))
        b, _ = labeled_entry(inner, "Password", self.p, show="•")
        b.grid(row=1, column=1, sticky="ew", padx=(0, 16))
        b, _ = labeled_combo(inner, "Role", self.r, ROLES)
        b.grid(row=1, column=2, sticky="ew")
        tk.Label(inner, text="Password: at least 8 characters with a letter and a number. To reset a "
                             "password, select the person below, type a new password and choose Reset password.",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 9), wraplength=820, justify="left").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(10, 14))
        btns = tk.Frame(inner, bg=CARD)
        btns.grid(row=3, column=0, columnspan=3, sticky="w")
        flat_btn(btns, "+  Add user", self.add, PRIMARY).pack(side="left", padx=(0, 10))
        flat_btn(btns, "Reset password", self.reset, GREEN).pack(side="left", padx=(0, 10))
        flat_btn(btns, "Remove user", self.remove, RED).pack(side="left", padx=(0, 10))
        flat_btn(btns, "Clear form", self.clear, "#eceefb", fg=PRIMARY).pack(side="left")

        tk.Label(self, text="People with access", bg=BG, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(20, 8))
        holder = card(self)
        holder.pack(fill="both", expand=True)
        frame, self.tree = make_tree(holder, ("user", "role", "added"),
                                     ("Username", "Role", "Added on"), (300, 150, 200), height=6)
        frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        me = self.app.user["username"].lower()
        for i, (name, role, added) in enumerate(db(
                "SELECT username, role, created_on FROM users ORDER BY role, username")):
            label = name + ("  (you)" if name.lower() == me else "")
            self.tree.insert("", "end", iid=name, values=(label, role, added),
                             tags=("odd",) if i % 2 else ())

    def clear(self):
        self.u.set("")
        self.p.set("")
        self.r.set("Staff")
        self.selected = None
        self.tree.selection_remove(self.tree.selection())

    def on_select(self, _e):
        sel = self.tree.selection()
        if sel:
            self.selected = sel[0]
            self.u.set(sel[0])
            self.p.set("")
            self.r.set(self.tree.item(sel[0])["values"][1])

    def add(self):
        name, pw = self.u.get().strip(), self.p.get()
        err = check_username(name) or check_password(pw)
        if err:
            messagebox.showerror("Cannot add user", err)
            return
        try:
            db("INSERT INTO users VALUES (?,?,?,?)", (name, hash_password(pw), self.r.get(), today()))
        except sqlite3.IntegrityError:
            messagebox.showerror("Cannot add user", "That username already exists.")
            return
        self.clear()
        self.refresh()

    def reset(self):
        if not self.selected:
            messagebox.showinfo("Select a user", "Select a person in the list first.")
            return
        pw = self.p.get()
        err = check_password(pw)
        if err:
            messagebox.showerror("Cannot reset password", err)
            return
        db("UPDATE users SET password_hash=? WHERE username=?", (hash_password(pw), self.selected))
        messagebox.showinfo("Password reset", f"New password set for {self.selected}.")
        self.clear()

    def remove(self):
        if not self.selected:
            messagebox.showinfo("Select a user", "Select a person in the list first.")
            return
        if self.selected.lower() == self.app.user["username"].lower():
            messagebox.showerror("Cannot remove", "You cannot remove your own account.")
            return
        if messagebox.askyesno("Remove user", f"Remove {self.selected}? They will no longer be able to sign in."):
            db("DELETE FROM users WHERE username=?", (self.selected,))
            self.clear()
            self.refresh()


if __name__ == "__main__":
    init_db()
    App().mainloop()