"""Virtual mouse for the headless compositor (wlr-virtual-pointer, spoken directly on the wire).

Server:  pointer.py serve <socket> <width> <height>
Client:  pointer.py send <socket> "move 10 20" "click 10 20 [right|middle]" "drag x1 y1 x2 y2" "scroll x y steps"
"""
import os, socket, struct, sys, time

mode, path = sys.argv[1], sys.argv[2]

if mode == "send":
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(path)
        s.sendall("\n".join(sys.argv[3:]).encode())
        s.shutdown(socket.SHUT_WR)
        print(s.recv(4096).decode(), end="")
    sys.exit(0)

WIDTH, HEIGHT = int(sys.argv[3]), int(sys.argv[4])
wl = socket.socket(socket.AF_UNIX)
wl.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
start = time.monotonic()


def request(obj, opcode, body=b""):
    wl.sendall(struct.pack("=II", obj, (len(body) + 8) << 16 | opcode) + body)


def text(value):
    raw = value.encode() + b"\0"
    return struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)


REGISTRY, SYNC, MANAGER, POINTER = 2, 3, 4, 5
request(1, 1, struct.pack("=I", REGISTRY))
request(1, 0, struct.pack("=I", SYNC))
buffer, bound, done = b"", False, False
while not done:
    buffer += wl.recv(65536)
    while len(buffer) >= 8:
        obj, word = struct.unpack("=II", buffer[:8])
        size = word >> 16
        if len(buffer) < size:
            break
        body, buffer = buffer[8:size], buffer[size:]
        if obj == REGISTRY and word & 0xFFFF == 0:
            name, length = struct.unpack("=II", body[:8])
            interface = body[8:8 + length - 1].decode()
            if interface == "zwlr_virtual_pointer_manager_v1":
                request(REGISTRY, 0, struct.pack("=I", name) + text(interface) + struct.pack("=II", 1, MANAGER))
                bound = True
        elif obj == SYNC:
            done = True
if not bound:
    sys.exit("the compositor has no zwlr_virtual_pointer_manager_v1")
request(MANAGER, 0, struct.pack("=II", 0, POINTER))

BUTTONS = {"left": 0x110, "right": 0x111, "middle": 0x112}
now = lambda: int((time.monotonic() - start) * 1000)


def move(x, y):
    request(POINTER, 1, struct.pack("=IIIII", now(), int(x), int(y), WIDTH, HEIGHT))
    request(POINTER, 4)


def button(name, down):
    request(POINTER, 2, struct.pack("=III", now(), BUTTONS[name], int(down)))
    request(POINTER, 4)
    time.sleep(0.04)


def run(line):
    verb, *a = line.split()
    if verb == "move":
        move(*a)
    elif verb == "click":
        move(a[0], a[1])
        time.sleep(0.08)
        button(a[2] if len(a) > 2 else "left", True)
        button(a[2] if len(a) > 2 else "left", False)
    elif verb == "drag":
        x1, y1, x2, y2 = map(float, a)
        move(x1, y1)
        time.sleep(0.08)
        button("left", True)
        for i in range(1, 13):
            move(x1 + (x2 - x1) * i / 12, y1 + (y2 - y1) * i / 12)
            time.sleep(0.02)
        button("left", False)
    elif verb == "scroll":
        move(a[0], a[1])
        steps = int(a[2])
        for _ in range(abs(steps)):
            request(POINTER, 5, struct.pack("=I", 0))
            request(POINTER, 7, struct.pack("=IIii", now(), 0, (15 if steps > 0 else -15) * 256, 1 if steps > 0 else -1))
            request(POINTER, 4)
            time.sleep(0.03)
    else:
        raise ValueError(verb)


if os.path.exists(path):
    os.unlink(path)
server = socket.socket(socket.AF_UNIX)
server.bind(path)
server.listen(4)
while True:
    conn, _ = server.accept()
    with conn:
        data = b""
        while chunk := conn.recv(4096):
            data += chunk
        try:
            for command in data.decode().splitlines():
                run(command)
        except (ValueError, KeyError, TypeError, IndexError) as e:
            conn.sendall(f"pointer: {e!r}\n".encode())
