'''
File format (one event per line):

    Peg Solitaire Record
    Board: English
    Size: 7
    Mode: Manual
    Moves:
    MOVE 1,3 3,3
    RANDOMIZE 0,2 0,3 0,4
    MOVE 3,1 3,3

MOVE lines hold "from" and "to" as [row,col]. 
RANDOMIZE lines hold the [row,col] of every peg on the board after the state was randomized.
'''

HEADER = "Peg Solitaire Record"
MOVE = "MOVE"
RANDOMIZE = "RANDOMIZE"

class RecordFormatError(ValueError):
    pass

class GameRecord:
    def __init__(self, board_type, size, mode, events=None):
        self.board_type = board_type
        self.size = size
        self.mode = mode
        self.events = list(events) if events else []

    def add_move(self, from_row, from_col, to_row, to_col):
        self.events.append((MOVE, (from_row, from_col, to_row, to_col)))

    def add_randomize(self, pegs):
        self.events.append((RANDOMIZE, [tuple(p) for p in pegs]))

    def to_text(self):
        lines = [HEADER,
                 f"Board: {self.board_type}",
                 f"Size: {self.size}",
                 f"Mode: {self.mode}",
                 "Moves:"]
        for kind, data in self.events:
            if kind == MOVE:
                fr, fc, tr, tc = data
                lines.append(f"{MOVE} {fr},{fc} {tr},{tc}")
            else:
                cells = " ".join(f"{r},{c}" for r, c in data)
                lines.append(f"{RANDOMIZE} {cells}")
        return "\n".join(lines) + "\n"

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_text())


def _parse_cell(text):
    try:
        row, col = text.split(",")
        return int(row), int(col)
    except ValueError:
        raise RecordFormatError(f"Bad position: '{text}'")


def _read_header_value(lines, index, label):
    if index >= len(lines) or not lines[index].startswith(label + ":"):
        raise RecordFormatError(f"Expected '{label}:' line in record file.")
    return lines[index].split(":", 1)[1].strip()


def parse_record(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or lines[0] != HEADER:
        raise RecordFormatError("This is not a Peg Solitaire record file.")
    board_type = _read_header_value(lines, 1, "Board")
    size_text = _read_header_value(lines, 2, "Size")
    mode = _read_header_value(lines, 3, "Mode")
    try:
        size = int(size_text)
    except ValueError:
        raise RecordFormatError(f"Bad board size: '{size_text}'")
    if len(lines) < 5 or lines[4] != "Moves:":
        raise RecordFormatError("Expected 'Moves:' line in record file.")

    record = GameRecord(board_type, size, mode)
    for line in lines[5:]:
        parts = line.split()
        kind, args = parts[0], parts[1:]
        if kind == MOVE and len(args) == 2:
            fr, fc = _parse_cell(args[0])
            tr, tc = _parse_cell(args[1])
            record.add_move(fr, fc, tr, tc)
        elif kind == RANDOMIZE and args:
            record.add_randomize([_parse_cell(a) for a in args])
        else:
            raise RecordFormatError(f"Unknown or incomplete line: '{line}'")
    return record


def load_record(path):
    with open(path, "r", encoding="utf-8") as f:
        return parse_record(f.read())
