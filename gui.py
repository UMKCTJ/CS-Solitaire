import tkinter as tk
from tkinter import filedialog, messagebox

from board import (BOARD_TYPES, DEFAULT_SIZE, DEFAULT_TYPE, EMPTY, MAX_SIZE,
                   MIN_SIZE, PEG)
from game import DEFAULT_MODE, GAME_MODES, create_game
from recording import RecordFormatError
from replay import Replay

BOARD_PIXELS = 360
AUTO_DELAY_MS = 300
REPLAY_DELAY_MS = 500


class StepTimer:
    def __init__(self, root, delay_ms, step, after_each):
        self.root = root
        self.delay_ms = delay_ms
        self.step = step
        self.after_each = after_each
        self._after_id = None

    @property
    def running(self):
        return self._after_id is not None

    def start(self):
        self.stop()
        self._after_id = self.root.after(self.delay_ms, self._tick)

    def stop(self):
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _tick(self):
        self._after_id = None
        keep_going = self.step()
        if keep_going:
            self._after_id = self.root.after(self.delay_ms, self._tick)
        self.after_each()


class SolitaireGUI:
    def __init__(self, root):
        self.root = root
        root.title("Peg Solitaire")
        self.game = create_game(DEFAULT_MODE, DEFAULT_TYPE, DEFAULT_SIZE)
        self.replay = None
        self.note = ""
        self.auto_timer = StepTimer(root, AUTO_DELAY_MS,
                                    self.auto_step, self.after_action)
        self.replay_timer = StepTimer(root, REPLAY_DELAY_MS,
                                      self.replay_step, self.refresh)

        # Text & Board Size
        tk.Label(root, text="Peg Solitaire", font=("Helvetica", 16, "bold")
                 ).grid(row=0, column=0, sticky="w", padx=10, pady=10)

        size_frame = tk.Frame(root)
        size_frame.grid(row=0, column=2, sticky="e", padx=10)
        tk.Label(size_frame, text="Board size").pack(side="left")
        self.size_var = tk.StringVar(master=root, value=str(DEFAULT_SIZE))
        size_box = tk.Spinbox(size_frame, from_=MIN_SIZE, to=MAX_SIZE, increment=2,
                              width=4, textvariable=self.size_var,
                              command=self.on_size_change)
        size_box.pack(side="left", padx=5)
        size_box.bind("<Return>", lambda e: self.on_size_change())
        size_box.bind("<FocusOut>", lambda e: self.on_size_change())

        # Board Type and Game Mode
        left = tk.Frame(root)
        left.grid(row=1, column=0, sticky="n", padx=10)
        tk.Label(left, text="Board Type").pack(anchor="w")
        self.type_var = tk.StringVar(master=root, value=DEFAULT_TYPE)
        for name in BOARD_TYPES:
            tk.Radiobutton(left, text=name, variable=self.type_var, value=name,
                           command=self.on_type_change).pack(anchor="w", padx=10)

        tk.Label(left, text="Game Mode").pack(anchor="w", pady=(15, 0))
        self.mode_var = tk.StringVar(master=root, value=DEFAULT_MODE)
        for name in GAME_MODES:
            tk.Radiobutton(left, text=name, variable=self.mode_var, value=name,
                           command=self.on_mode_change).pack(anchor="w", padx=10)

        # The Board
        self.canvas = tk.Canvas(root, width=BOARD_PIXELS + 2, height=BOARD_PIXELS + 2,
                                bg="white", highlightthickness=0)
        self.canvas.grid(row=1, column=1, padx=20)
        self.canvas.bind("<Button-1>", self.on_click)

        # Buttons
        buttons = tk.Frame(root)
        buttons.grid(row=1, column=2, sticky="n", padx=10, pady=20)
        self.new_button = tk.Button(buttons, text="New Game", width=10,
                                    command=self.on_new_game)
        self.new_button.pack(pady=4)
        self.random_button = tk.Button(buttons, text="Randomize", width=10,
                                       command=self.on_randomize)
        self.random_button.pack(pady=4)
        self.step_button = tk.Button(buttons, text="Step", width=10,
                                     command=self.on_step)
        self.step_button.pack(pady=4)
        self.play_button = tk.Button(buttons, text="Autoplay", width=10,
                                     command=self.on_play)
        self.play_button.pack(pady=4)
        self.replay_button = tk.Button(buttons, text="Replay...", width=10,
                                       command=self.on_replay)
        self.replay_button.pack(pady=(20, 4))

        # Record & Status
        self.record_var = tk.BooleanVar(master=root, value=False)
        self.record_box = tk.Checkbutton(root, text="Record game",
                                         variable=self.record_var,
                                         command=self.on_record_toggle)
        self.record_box.grid(row=2, column=0, sticky="w", padx=10, pady=10)
        self.status = tk.Label(root, text="", font=("Helvetica", 11),
                               wraplength=420, justify="left")
        self.status.grid(row=2, column=1, columnspan=2, sticky="w", pady=10)

        self.begin_game_session()

    # Starting a fresh game object
    def busy(self):
        return self.auto_timer.running or self.replay is not None

    def begin_game_session(self):
        self.auto_timer.stop()
        self.replay_timer.stop()
        self.replay = None
        self.note = ""
        if self.record_var.get():
            self.game.start_recording()
        self.refresh()

    # Confirm
    def confirm_abandon(self):
        if self.replay is not None:
            return True
        if not self.game.is_in_progress():
            return True
        return messagebox.askyesno(
            "Abandon game?", "The current game will be abandoned. Continue?")

    def on_size_change(self):
        if self.size_var.get() == str(self.game.size):
            return
        if not self.confirm_abandon():
            self.size_var.set(str(self.game.size))
            return
        self.leave_replay_if_running()
        if not self.game.set_size(self.size_var.get()):
            # Revert to last valid size
            self.size_var.set(str(self.game.size))
        self.begin_game_session()

    def on_type_change(self):
        if self.type_var.get() == self.game.board_type:
            return
        if not self.confirm_abandon():
            self.type_var.set(self.game.board_type)
            return
        self.leave_replay_if_running()
        self.game.set_board_type(self.type_var.get())
        self.begin_game_session()

    def on_mode_change(self):
        if self.mode_var.get() == self.game.mode:
            return
        if not self.confirm_abandon():
            self.mode_var.set(self.game.mode)
            return
        self.leave_replay_if_running()
        self.game = create_game(self.mode_var.get(), self.game.board_type,
                                self.game.size)
        self.begin_game_session()

    def on_new_game(self):
        self.leave_replay_if_running()
        self.game.new_game()
        self.begin_game_session()

    def on_record_toggle(self):
        if self.replay is not None:
            return
        self.note = ""
        if self.record_var.get():
            if not self.game.start_recording():
                self.note = "Recording will start with the next new game."
        else:
            self.game.stop_recording()
        self.refresh()

    # Playing
    def on_click(self, event):
        if self.busy():
            return
        cell = self.cell_px()
        self.note = ""
        self.game.click(event.y // cell, event.x // cell)
        self.after_action()

    def on_randomize(self):
        if self.busy():
            return
        self.note = ""
        self.game.randomize()
        self.after_action()

    def on_step(self):
        if self.busy() or not self.game.can_step():
            return
        self.note = ""
        self.game.step()
        self.after_action()

    def on_play(self):
        if self.busy() or not self.game.can_step():
            return
        self.note = ""
        self.auto_timer.start()
        self.refresh()

    def auto_step(self):
        self.game.step()
        return self.game.can_step()

    def after_action(self):
        self.refresh()
        if self.game.is_over and self.game.is_recording():
            self.offer_save_record()

    def offer_save_record(self):
        record = self.game.stop_recording()
        path = filedialog.asksaveasfilename(
            title="Save game record", defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            self.note = "(Record not saved.)"
        else:
            try:
                record.save(path)
                self.note = f"Record saved to {path}."
            except OSError as exc:
                messagebox.showerror("Save failed", str(exc))
        self.refresh()

    # Replay
    def on_replay(self):
        if self.replay is not None or not self.confirm_abandon():
            return
        path = filedialog.askopenfilename(
            title="Open game record",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            replay = Replay.from_file(path)
        except (OSError, RecordFormatError) as exc:
            messagebox.showerror("Cannot replay", str(exc))
            return
        self.auto_timer.stop()
        self.note = ""
        self.replay = replay
        self.game = replay.game
        self.size_var.set(str(self.game.size))
        self.type_var.set(self.game.board_type)
        self.mode_var.set(self.game.mode)
        self.refresh()
        self.replay_timer.start()

    def replay_step(self):
        try:
            self.replay.step()
        except RecordFormatError as exc:
            messagebox.showerror("Replay stopped", str(exc))
            self.note = "Replay stopped."
            self.replay = None
            return False
        if self.replay.is_finished():
            self.note = "Replay finished."
            self.replay = None
            return False
        return True

    def leave_replay_if_running(self):
        if self.replay is not None:
            self.replay_timer.stop()
            self.replay = None
            self.game = create_game(self.mode_var.get(), self.type_var.get(),
                                    self.game.size)

    # Draw / Update Board
    def cell_px(self):
        return BOARD_PIXELS // self.game.board.size

    def status_text(self):
        if self.replay is not None:
            text = self.replay.message
        else:
            text = f"{self.game.message} {self.note}".strip()
        if self.game.is_recording():
            text += "  [Recording]"
        return text

    def refresh(self):
        self.draw_board()
        self.update_buttons()
        self.status.config(text=self.status_text())

    def update_buttons(self):
        busy = self.busy()
        self.random_button.config(
            state="normal" if not busy and self.game.can_randomize() else "disabled")
        step_ok = not busy and self.game.can_step()
        self.step_button.config(state="normal" if step_ok else "disabled")
        self.play_button.config(state="normal" if step_ok else "disabled")
        replaying = self.replay is not None
        self.replay_button.config(state="disabled" if replaying else "normal")
        self.record_box.config(state="disabled" if replaying else "normal")

    def draw_board(self):
        c = self.canvas
        c.delete("all")
        board = self.game.board
        cell = self.cell_px()
        r_peg = cell // 4
        targets = self.game.get_highlighted_destinations()
        for row in range(board.size):
            for col in range(board.size):
                state = board.get_cell(row, col)
                if state not in (PEG, EMPTY):
                    continue
                x1, y1 = col * cell + 1, row * cell + 1
                x2, y2 = x1 + cell, y1 + cell
                # Square drawn with four lines
                c.create_line(x1, y1, x2, y1)
                c.create_line(x1, y2, x2, y2)
                c.create_line(x1, y1, x1, y2)
                c.create_line(x2, y1, x2, y2)
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                box = (cx - r_peg, cy - r_peg, cx + r_peg, cy + r_peg)
                if state == PEG:
                    color = "red" if self.game.selected == (row, col) else "black"
                    c.create_oval(*box, fill=color)
                elif (row, col) in targets:
                    c.create_oval(*box, fill="light green", outline="green")
                else:
                    c.create_oval(*box, outline="gray")
