# 지킴이: 8787 이 닫혀 있으면 bridge.py 를 창 없이 띄운다. 예약 작업(윈도우)·launchd/cron(맥) 으로 몇 분마다 부른다.
import socket, subprocess, sys, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("VOICE_BRIDGE_PORT", "8787"))
def up():
    s = socket.socket(); s.settimeout(1.5)
    try: s.connect(("127.0.0.1", PORT)); return True
    except OSError: return False
    finally: s.close()
if up(): sys.exit(0)
exe = sys.executable
if os.name == "nt":
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw): exe = pyw
flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
subprocess.Popen([exe, str(HERE / "bridge.py")], creationflags=flags, close_fds=True, start_new_session=(os.name != "nt"),
                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(HERE))
