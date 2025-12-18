import customtkinter as ctk
import sqlite3
import threading
import time
import webbrowser
from datetime import datetime, date

# --- Configuration & Theme (Fluent Design Inspired) ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

# --- Constants ---
FONT_HERO = ("Segoe UI Variable Display", 32, "bold")
FONT_HEADER = ("Segoe UI Variable Display", 24, "bold")
FONT_SUBHEADER = ("Segoe UI Variable Text", 18, "bold")
FONT_BODY = ("Segoe UI Variable Text", 14)
FONT_SMALL = ("Segoe UI Variable Text", 12)

# Fluent Dark Palette
COLOR_BG = "#202020"        # Main Background
COLOR_SURFACE = "#2d2d2d"   # Cards/Sidebar
COLOR_SURFACE_HOVER = "#3a3a3a"
COLOR_ACCENT = "#60CDFF"    # Windows 11 Blue
COLOR_ACCENT_HOVER = "#4CC2FF"
COLOR_TEXT_PRIMARY = "#ffffff"
COLOR_TEXT_SECONDARY = "#a0a0a0"
COLOR_DANGER = "#FF453A"
COLOR_SUCCESS = "#30D158"
COLOR_WARNING = "#FFD60A"

class DatabaseManager:
    def __init__(self, db_name="student_data.db"):
        self.db_name = db_name
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(self.db_name, check_same_thread=False)

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Tasks
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                priority TEXT DEFAULT 'Medium',
                created_at DATE DEFAULT CURRENT_DATE
            )
        """)
        
        # Notes (Upgraded for Multi-notes)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notes_v2 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Focus Sessions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS focus_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                duration_minutes INTEGER,
                session_date DATE DEFAULT CURRENT_DATE,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # DSA Progress
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dsa_progress (
                problem_name TEXT PRIMARY KEY,
                topic TEXT,
                completed INTEGER DEFAULT 0
            )
        """)
        
        # Migration for Notes (if old table exists)
        try:
            cursor.execute("SELECT count(*) FROM notes_v2")
        except sqlite3.OperationalError:
            # Table doesn't exist or is empty, check for old notes
            try:
                cursor.execute("SELECT content FROM notes WHERE id=1")
                old_content = cursor.fetchone()
                if old_content:
                    cursor.execute("INSERT INTO notes_v2 (title, content) VALUES (?, ?)", ("Quick Note (Migrated)", old_content[0]))
            except:
                pass # Old table might not exist either

        # Seed initial note if empty
        cursor.execute("SELECT count(*) FROM notes_v2")
        if cursor.fetchone()[0] == 0:
            cursor.execute("INSERT INTO notes_v2 (title, content) VALUES (?, ?)", ("Welcome Note", "Welcome to your new Productivity Suite!\n\nCreate new notes using the sidebar."))

        conn.commit()
        conn.close()

class SidebarButton(ctk.CTkButton):
    def __init__(self, master, text, icon, command):
        super().__init__(
            master, 
            text=f"{icon}   {text}", 
            font=FONT_BODY,
            fg_color="transparent", 
            text_color=COLOR_TEXT_SECONDARY,
            hover_color=COLOR_SURFACE_HOVER,
            anchor="w",
            height=45,
            corner_radius=8,
            command=command
        )
    
    def set_active(self, active):
        if active:
            self.configure(fg_color=COLOR_SURFACE_HOVER, text_color=COLOR_TEXT_PRIMARY, border_width=2, border_color=COLOR_SURFACE_HOVER) # Subtle highlight
            # Ideally we'd use a left border indicator, but ctk button borders are all around.
            # We can simulate active state with a lighter background.
        else:
            self.configure(fg_color="transparent", text_color=COLOR_TEXT_SECONDARY, border_width=0)

class Sidebar(ctk.CTkFrame):
    def __init__(self, master, command=None):
        super().__init__(master, width=240, corner_radius=0, fg_color=COLOR_SURFACE)
        self.command = command
        self.buttons = {}

        # Logo Area
        logo_frame = ctk.CTkFrame(self, fg_color="transparent")
        logo_frame.pack(pady=(40, 40), padx=20, fill="x")
        
        ctk.CTkLabel(logo_frame, text="Student", font=("Segoe UI Variable Display", 28, "bold"), text_color=COLOR_ACCENT).pack(anchor="w")
        ctk.CTkLabel(logo_frame, text="Productivity Suite", font=("Segoe UI Variable Display", 20), text_color=COLOR_TEXT_PRIMARY).pack(anchor="w")

        # Navigation
        self.add_nav_item("Dashboard", "📊")
        self.add_nav_item("Tasks", "✅")
        self.add_nav_item("Notes", "📒")
        self.add_nav_item("DSA Tracker", "🧩")
        self.add_nav_item("Focus Timer", "⏱️")

        # Bottom Info
        ctk.CTkLabel(self, text="v2.0.0 • Microsoft Style", font=FONT_SMALL, text_color=COLOR_TEXT_SECONDARY).pack(side="bottom", pady=20)

    def add_nav_item(self, name, icon):
        btn = SidebarButton(self, name, icon, lambda n=name: self.command(n))
        btn.pack(pady=4, padx=15, fill="x")
        self.buttons[name] = btn

    def select_item(self, name):
        for key, btn in self.buttons.items():
            btn.set_active(key == name)

class DashboardFrame(ctk.CTkFrame):
    def __init__(self, master, db):
        super().__init__(master, fg_color="transparent")
        self.db = db
        
        # Welcome Header
        hour = datetime.now().hour
        greeting = "Good Morning" if hour < 12 else "Good Afternoon" if hour < 18 else "Good Evening"
        
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 30))
        ctk.CTkLabel(header_frame, text=f"{greeting}, Student", font=FONT_HERO, text_color=COLOR_TEXT_PRIMARY).pack(anchor="w")
        ctk.CTkLabel(header_frame, text=f"Here is your daily overview for {date.today().strftime('%B %d, %Y')}", font=FONT_BODY, text_color=COLOR_TEXT_SECONDARY).pack(anchor="w")

        # Summary Cards Grid
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", pady=(0, 30))
        grid.grid_columnconfigure((0, 1, 2), weight=1)

        self.card_tasks = self.create_summary_card(grid, 0, "Pending Tasks", "0", "High Priority", COLOR_WARNING)
        self.card_focus = self.create_summary_card(grid, 1, "Focus Time", "0m", "Today", COLOR_ACCENT)
        self.card_dsa = self.create_summary_card(grid, 2, "DSA Solved", "0", "Total Problems", COLOR_SUCCESS)

        # Recent Activity / Quote
        content_grid = ctk.CTkFrame(self, fg_color="transparent")
        content_grid.pack(fill="both", expand=True)
        content_grid.grid_columnconfigure(0, weight=2)
        content_grid.grid_columnconfigure(1, weight=1)

        # Left: High Priority Tasks Preview
        self.tasks_preview = ctk.CTkFrame(content_grid, fg_color=COLOR_SURFACE, corner_radius=12)
        self.tasks_preview.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        ctk.CTkLabel(self.tasks_preview, text="High Priority Tasks", font=FONT_SUBHEADER).pack(anchor="w", padx=20, pady=20)
        self.tasks_container = ctk.CTkFrame(self.tasks_preview, fg_color="transparent")
        self.tasks_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        # Right: Quote
        quote_frame = ctk.CTkFrame(content_grid, fg_color=COLOR_SURFACE, corner_radius=12)
        quote_frame.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(quote_frame, text="Daily Inspiration", font=FONT_SUBHEADER).pack(anchor="w", padx=20, pady=20)
        ctk.CTkLabel(quote_frame, text='"The secret of getting ahead is getting started."', font=("Segoe UI", 16, "italic"), wraplength=200).pack(expand=True)

        self.refresh_data()

    def create_summary_card(self, parent, col, title, value, subtitle, color):
        card = ctk.CTkFrame(parent, fg_color=COLOR_SURFACE, corner_radius=12)
        card.grid(row=0, column=col, sticky="ew", padx=10)
        
        ctk.CTkLabel(card, text=title, font=FONT_BODY, text_color=COLOR_TEXT_SECONDARY).pack(anchor="w", padx=20, pady=(20, 5))
        val_lbl = ctk.CTkLabel(card, text=value, font=("Segoe UI Variable Display", 36, "bold"), text_color=color)
        val_lbl.pack(anchor="w", padx=20)
        ctk.CTkLabel(card, text=subtitle, font=FONT_SMALL, text_color=COLOR_TEXT_SECONDARY).pack(anchor="w", padx=20, pady=(5, 20))
        return val_lbl

    def refresh_data(self):
        conn = self.db.get_connection()
        
        # Tasks
        pending = conn.execute("SELECT count(*) FROM tasks WHERE completed = 0").fetchone()[0]
        high_pri = conn.execute("SELECT count(*) FROM tasks WHERE completed = 0 AND priority = 'High'").fetchone()[0]
        self.card_tasks.configure(text=str(pending))
        
        # Focus
        today = date.today().isoformat()
        focus_mins = conn.execute("SELECT sum(duration_minutes) FROM focus_sessions WHERE session_date = ?", (today,)).fetchone()[0]
        focus_mins = focus_mins if focus_mins else 0
        self.card_focus.configure(text=f"{focus_mins}m")

        # DSA
        dsa_solved = conn.execute("SELECT count(*) FROM dsa_progress WHERE completed = 1").fetchone()[0]
        self.card_dsa.configure(text=str(dsa_solved))

        # High Priority List
        for widget in self.tasks_container.winfo_children():
            widget.destroy()
            
        high_tasks = conn.execute("SELECT task FROM tasks WHERE completed = 0 AND priority = 'High' LIMIT 5").fetchall()
        if not high_tasks:
            ctk.CTkLabel(self.tasks_container, text="No high priority tasks pending.", text_color=COLOR_TEXT_SECONDARY).pack(anchor="w")
        else:
            for (task_text,) in high_tasks:
                row = ctk.CTkFrame(self.tasks_container, fg_color="transparent")
                row.pack(fill="x", pady=5)
                ctk.CTkLabel(row, text="🔴", font=("Arial", 10)).pack(side="left", padx=(0, 10))
                ctk.CTkLabel(row, text=task_text, font=FONT_BODY).pack(side="left")

        conn.close()

class TasksFrame(ctk.CTkFrame):
    def __init__(self, master, db):
        super().__init__(master, fg_color="transparent")
        self.db = db
        
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 20))
        ctk.CTkLabel(header, text="Tasks", font=FONT_HEADER).pack(side="left")
        
        # Input Bar
        input_frame = ctk.CTkFrame(self, fg_color=COLOR_SURFACE, corner_radius=10)
        input_frame.pack(fill="x", pady=(0, 20))
        
        self.task_entry = ctk.CTkEntry(input_frame, placeholder_text="Add a new task...", height=45, font=FONT_BODY, border_width=0, fg_color="transparent")
        self.task_entry.pack(side="left", expand=True, fill="x", padx=15)
        self.task_entry.bind("<Return>", lambda e: self.add_task())

        self.priority_var = ctk.StringVar(value="Medium")
        priority_menu = ctk.CTkOptionMenu(
            input_frame, 
            values=["High", "Medium", "Low"],
            variable=self.priority_var,
            width=100,
            fg_color=COLOR_BG,
            button_color=COLOR_SURFACE_HOVER,
            button_hover_color=COLOR_ACCENT,
            text_color=COLOR_TEXT_PRIMARY
        )
        priority_menu.pack(side="left", padx=10)

        ctk.CTkButton(input_frame, text="Add", width=80, height=35, fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER, text_color="black", command=self.add_task).pack(side="left", padx=10)

        # Task List
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(expand=True, fill="both")
        
        self.load_tasks()

    def add_task(self):
        text = self.task_entry.get().strip()
        if text:
            conn = self.db.get_connection()
            conn.execute("INSERT INTO tasks (task, completed, priority) VALUES (?, 0, ?)", (text, self.priority_var.get()))
            conn.commit()
            conn.close()
            self.task_entry.delete(0, 'end')
            self.load_tasks()

    def load_tasks(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        conn = self.db.get_connection()
        tasks = conn.execute("SELECT id, task, completed, priority FROM tasks ORDER BY completed ASC, CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 END").fetchall()
        conn.close()

        for t_id, text, completed, priority in tasks:
            self.create_task_item(t_id, text, completed, priority)

    def create_task_item(self, t_id, text, completed, priority):
        color_map = {"High": COLOR_DANGER, "Medium": COLOR_WARNING, "Low": COLOR_SUCCESS}
        accent = color_map.get(priority, "gray")
        
        card = ctk.CTkFrame(self.scroll_frame, fg_color=COLOR_SURFACE, corner_radius=8)
        card.pack(fill="x", pady=4)

        # Priority Indicator Strip
        strip = ctk.CTkFrame(card, width=4, fg_color=accent if not completed else "gray", corner_radius=0)
        strip.pack(side="left", fill="y")

        var = ctk.BooleanVar(value=bool(completed))
        chk = ctk.CTkCheckBox(
            card, 
            text=text, 
            variable=var, 
            font=FONT_BODY,
            checkbox_width=20, checkbox_height=20,
            border_width=2,
            fg_color=COLOR_ACCENT,
            hover_color=COLOR_ACCENT_HOVER,
            command=lambda: self.toggle_task(t_id, var.get())
        )
        if completed:
            chk.configure(text_color=COLOR_TEXT_SECONDARY)
        chk.pack(side="left", padx=15, pady=15)

        ctk.CTkLabel(card, text=priority, font=FONT_SMALL, text_color=accent if not completed else "gray").pack(side="left", padx=10)

        ctk.CTkButton(
            card, 
            text="×", 
            width=30, 
            height=30,
            fg_color="transparent", 
            hover_color=COLOR_BG,
            text_color=COLOR_DANGER,
            font=("Arial", 18),
            command=lambda: self.delete_task(t_id)
        ).pack(side="right", padx=10)

    def toggle_task(self, t_id, val):
        conn = self.db.get_connection()
        conn.execute("UPDATE tasks SET completed = ? WHERE id = ?", (1 if val else 0, t_id))
        conn.commit()
        conn.close()
        self.load_tasks()

    def delete_task(self, t_id):
        conn = self.db.get_connection()
        conn.execute("DELETE FROM tasks WHERE id = ?", (t_id,))
        conn.commit()
        conn.close()
        self.load_tasks()

class NotesFrame(ctk.CTkFrame):
    def __init__(self, master, db):
        super().__init__(master, fg_color="transparent")
        self.db = db
        self.current_note_id = None
        
        # Layout: Sidebar (List) | Editor
        self.grid_columnconfigure(0, weight=1) # List
        self.grid_columnconfigure(1, weight=3) # Editor
        self.grid_rowconfigure(0, weight=1)

        # --- Left: Note List ---
        list_frame = ctk.CTkFrame(self, fg_color=COLOR_SURFACE, corner_radius=12)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        # Header
        list_header = ctk.CTkFrame(list_frame, fg_color="transparent")
        list_header.pack(fill="x", padx=15, pady=15)
        ctk.CTkLabel(list_header, text="Notes", font=FONT_SUBHEADER).pack(side="left")
        ctk.CTkButton(list_header, text="+", width=30, height=30, fg_color=COLOR_ACCENT, text_color="black", command=self.create_new_note).pack(side="right")

        self.notes_scroll = ctk.CTkScrollableFrame(list_frame, fg_color="transparent")
        self.notes_scroll.pack(expand=True, fill="both", padx=5, pady=5)

        # --- Right: Editor ---
        editor_frame = ctk.CTkFrame(self, fg_color=COLOR_SURFACE, corner_radius=12)
        editor_frame.grid(row=0, column=1, sticky="nsew")
        
        self.title_entry = ctk.CTkEntry(editor_frame, placeholder_text="Note Title", font=FONT_HEADER, fg_color="transparent", border_width=0)
        self.title_entry.pack(fill="x", padx=20, pady=(20, 10))
        self.title_entry.bind("<KeyRelease>", self.save_current_note)

        self.content_text = ctk.CTkTextbox(editor_frame, font=("Consolas", 14), fg_color="transparent", wrap="word")
        self.content_text.pack(expand=True, fill="both", padx=20, pady=(0, 20))
        self.content_text.bind("<KeyRelease>", self.save_current_note)

        self.load_notes_list()

    def load_notes_list(self):
        for w in self.notes_scroll.winfo_children():
            w.destroy()
        
        conn = self.db.get_connection()
        notes = conn.execute("SELECT id, title, updated_at FROM notes_v2 ORDER BY updated_at DESC").fetchall()
        conn.close()

        if not notes:
            self.create_new_note()
            return

        for n_id, title, updated in notes:
            btn = ctk.CTkButton(
                self.notes_scroll,
                text=title if title else "Untitled",
                font=FONT_BODY,
                fg_color="transparent",
                text_color=COLOR_TEXT_PRIMARY,
                hover_color=COLOR_BG,
                anchor="w",
                command=lambda i=n_id: self.load_note_content(i)
            )
            btn.pack(fill="x", pady=2)
        
        if self.current_note_id is None and notes:
            self.load_note_content(notes[0][0])

    def create_new_note(self):
        conn = self.db.get_connection()
        cursor = conn.execute("INSERT INTO notes_v2 (title, content) VALUES (?, ?)", ("New Note", ""))
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        self.load_notes_list()
        self.load_note_content(new_id)

    def load_note_content(self, note_id):
        self.current_note_id = note_id
        conn = self.db.get_connection()
        note = conn.execute("SELECT title, content FROM notes_v2 WHERE id = ?", (note_id,)).fetchone()
        conn.close()
        
        if note:
            self.title_entry.delete(0, 'end')
            self.title_entry.insert(0, note[0])
            self.content_text.delete("0.0", 'end')
            self.content_text.insert("0.0", note[1])

    def save_current_note(self, event=None):
        if not self.current_note_id:
            return
        
        title = self.title_entry.get()
        content = self.content_text.get("0.0", "end")
        
        conn = self.db.get_connection()
        conn.execute("UPDATE notes_v2 SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (title, content, self.current_note_id))
        conn.commit()
        conn.close()
        
        # Refresh list titles if title changed (debounce could be added here)
        # For simplicity, we won't reload the whole list on every keypress, maybe just on focus out or periodically.

class DSAFrame(ctk.CTkFrame):
    def __init__(self, master, db):
        super().__init__(master, fg_color="transparent")
        self.db = db
        
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 20))
        ctk.CTkLabel(header, text="NeetCode 250 Tracker", font=FONT_HEADER).pack(side="left")
        
        self.progress_label = ctk.CTkLabel(header, text="0/250", font=FONT_SUBHEADER, text_color=COLOR_ACCENT)
        self.progress_label.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(self, height=12, corner_radius=6, fg_color=COLOR_SURFACE, progress_color=COLOR_ACCENT)
        self.progress_bar.pack(fill="x", pady=(0, 20))
        self.progress_bar.set(0)

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(expand=True, fill="both")

        self.dsa_data = {
            "Arrays & Hashing": ["Contains Duplicate", "Valid Anagram", "Two Sum", "Group Anagrams"],
            "Two Pointers": ["Valid Palindrome", "3Sum", "Container With Most Water"],
            "Stack": ["Valid Parentheses", "Min Stack", "Evaluate Reverse Polish Notation"],
            "Binary Search": ["Binary Search", "Search a 2D Matrix", "Koko Eating Bananas"],
            "Sliding Window": ["Best Time to Buy and Sell Stock", "Longest Substring Without Repeating Characters"],
            "Linked List": ["Reverse Linked List", "Merge Two Sorted Lists", "Reorder List"]
        }
        
        self.load_dsa()

    def load_dsa(self):
        conn = self.db.get_connection()
        completed = {row[0] for row in conn.execute("SELECT problem_name FROM dsa_progress WHERE completed = 1").fetchall()}
        conn.close()

        count = len(completed)
        self.progress_label.configure(text=f"{count} / 250 Solved")
        self.progress_bar.set(count / 250)

        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        for topic, problems in self.dsa_data.items():
            self.create_topic_section(topic, problems, completed)

    def create_topic_section(self, topic, problems, completed_set):
        topic_frame = ctk.CTkFrame(self.scroll_frame, fg_color=COLOR_SURFACE, corner_radius=10)
        topic_frame.pack(fill="x", pady=8)
        
        ctk.CTkLabel(topic_frame, text=topic, font=("Segoe UI Variable Display", 16, "bold")).pack(anchor="w", padx=20, pady=15)

        for prob in problems:
            row = ctk.CTkFrame(topic_frame, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=2)
            
            var = ctk.BooleanVar(value=(prob in completed_set))
            chk = ctk.CTkCheckBox(
                row, 
                text=prob, 
                variable=var,
                font=FONT_BODY,
                checkbox_width=20, checkbox_height=20,
                fg_color=COLOR_SUCCESS,
                hover_color="#28b04a",
                command=lambda p=prob, t=topic, v=var: self.toggle_problem(p, t, v)
            )
            chk.pack(side="left")

            ctk.CTkButton(
                row, 
                text="Solve ↗", 
                width=70, 
                height=24,
                font=FONT_SMALL,
                fg_color=COLOR_BG,
                hover_color=COLOR_SURFACE_HOVER,
                text_color=COLOR_ACCENT,
                command=lambda: webbrowser.open(f"https://leetcode.com/problemset/all/?search={prob.replace(' ', '%20')}")
            ).pack(side="right")
        
        # Spacer at bottom of card
        ctk.CTkFrame(topic_frame, height=10, fg_color="transparent").pack()

    def toggle_problem(self, problem, topic, var):
        conn = self.db.get_connection()
        conn.execute("""
            INSERT INTO dsa_progress (problem_name, topic, completed) 
            VALUES (?, ?, ?)
            ON CONFLICT(problem_name) DO UPDATE SET completed=excluded.completed
        """, (problem, topic, 1 if var.get() else 0))
        conn.commit()
        conn.close()
        self.load_dsa()

class TimerFrame(ctk.CTkFrame):
    def __init__(self, master, db):
        super().__init__(master, fg_color="transparent")
        self.db = db
        
        self.is_running = False
        self.default_time = 25 * 60
        self.time_left = self.default_time
        self.mode = "Focus" 

        # Center Container
        container = ctk.CTkFrame(self, fg_color=COLOR_SURFACE, corner_radius=20)
        container.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.6, relheight=0.7)

        ctk.CTkLabel(container, text="Focus Timer", font=FONT_HEADER).pack(pady=(40, 10))
        
        self.status_label = ctk.CTkLabel(container, text="Ready to Focus?", font=FONT_SUBHEADER, text_color=COLOR_TEXT_SECONDARY)
        self.status_label.pack(pady=(0, 30))

        # Timer
        self.timer_label = ctk.CTkLabel(container, text="25:00", font=("Segoe UI Variable Display", 100, "bold"), text_color=COLOR_ACCENT)
        self.timer_label.pack(pady=20)

        # Controls
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(pady=30)

        self.start_btn = ctk.CTkButton(btn_frame, text="Start Focus", width=140, height=50, font=FONT_SUBHEADER, fg_color=COLOR_ACCENT, text_color="black", hover_color=COLOR_ACCENT_HOVER, corner_radius=25, command=self.toggle_timer)
        self.start_btn.pack(side="left", padx=15)

        ctk.CTkButton(btn_frame, text="Reset", width=100, height=50, font=FONT_SUBHEADER, fg_color="transparent", border_width=2, border_color=COLOR_TEXT_SECONDARY, text_color=COLOR_TEXT_SECONDARY, corner_radius=25, command=self.reset_timer).pack(side="left", padx=15)

        # Modes
        mode_frame = ctk.CTkFrame(container, fg_color="transparent")
        mode_frame.pack(pady=20)
        ctk.CTkButton(mode_frame, text="Focus (25m)", width=100, fg_color=COLOR_BG, command=lambda: self.set_mode(25, "Focus")).pack(side="left", padx=5)
        ctk.CTkButton(mode_frame, text="Short Break (5m)", width=100, fg_color=COLOR_BG, command=lambda: self.set_mode(5, "Short Break")).pack(side="left", padx=5)
        ctk.CTkButton(mode_frame, text="Long Break (15m)", width=100, fg_color=COLOR_BG, command=lambda: self.set_mode(15, "Long Break")).pack(side="left", padx=5)

    def toggle_timer(self):
        if self.is_running:
            self.is_running = False
            self.start_btn.configure(text="Resume", fg_color=COLOR_ACCENT)
        else:
            self.is_running = True
            self.start_btn.configure(text="Pause", fg_color=COLOR_DANGER)
            threading.Thread(target=self.run_timer, daemon=True).start()

    def run_timer(self):
        while self.is_running and self.time_left > 0:
            time.sleep(1)
            if self.is_running:
                self.time_left -= 1
                self.update_display()
        
        if self.time_left == 0 and self.is_running:
            self.is_running = False
            self.complete_session()

    def complete_session(self):
        self.start_btn.configure(text="Start", fg_color=COLOR_ACCENT)
        self.status_label.configure(text="Session Complete!")
        
        # Log session if it was a Focus session
        if self.mode == "Focus":
            conn = self.db.get_connection()
            conn.execute("INSERT INTO focus_sessions (duration_minutes) VALUES (?)", (self.default_time // 60,))
            conn.commit()
            conn.close()

    def update_display(self):
        mins, secs = divmod(self.time_left, 60)
        self.timer_label.configure(text=f"{mins:02d}:{secs:02d}")

    def reset_timer(self):
        self.is_running = False
        self.start_btn.configure(text="Start", fg_color=COLOR_ACCENT)
        self.set_mode(self.default_time // 60, self.mode)

    def set_mode(self, minutes, mode_name):
        self.is_running = False
        self.mode = mode_name
        self.default_time = minutes * 60
        self.time_left = self.default_time
        self.update_display()
        self.status_label.configure(text=f"{mode_name} Mode")
        self.start_btn.configure(text="Start", fg_color=COLOR_ACCENT)

class ProductivityApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Student Productivity Suite")
        self.geometry("1200x800")
        self.configure(fg_color=COLOR_BG)
        
        # Layout
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.db = DatabaseManager()

        # Sidebar
        self.sidebar = Sidebar(self, command=self.show_frame)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        # Content Area
        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=0, column=1, sticky="nsew", padx=40, pady=40)
        self.content_area.grid_columnconfigure(0, weight=1)
        self.content_area.grid_rowconfigure(0, weight=1)

        # Frames
        self.frames = {}
        self.frames["Dashboard"] = DashboardFrame(self.content_area, self.db)
        self.frames["Tasks"] = TasksFrame(self.content_area, self.db)
        self.frames["Notes"] = NotesFrame(self.content_area, self.db)
        self.frames["DSA Tracker"] = DSAFrame(self.content_area, self.db)
        self.frames["Focus Timer"] = TimerFrame(self.content_area, self.db)

        self.show_frame("Dashboard")

    def show_frame(self, name):
        self.sidebar.select_item(name)
        
        # Hide all
        for frame in self.frames.values():
            frame.grid_forget()
        
        # Show selected
        frame = self.frames[name]
        frame.grid(row=0, column=0, sticky="nsew")
        
        # Refresh data if applicable
        if hasattr(frame, 'refresh_data'):
            frame.refresh_data()
        if hasattr(frame, 'load_tasks'):
            frame.load_tasks()
        if hasattr(frame, 'load_notes_list'):
            frame.load_notes_list()
        if hasattr(frame, 'load_dsa'):
            frame.load_dsa()

if __name__ == "__main__":
    app = ProductivityApp()
    app.mainloop()
