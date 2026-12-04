# 총괄 세션이 음성 지시를 실행하기 "전에" 부른다 — 받은 메시지 전체를 표준 입력으로 넘기면 서버에 번호·코드·본문을 대조한다.
# 맞으면 "확인됨 #번호" · 종료 0 (코드는 이때 한 번 쓰고 사라진다 — 같은 메시지로 두 번 부르면 두 번째는 거절)
# 틀리면 "거절: 사유" · 종료 4 → 실행하지 말고 사용자에게 알린다 · 서버에 못 닿으면 종료 3 → 실행하지 않는다
#
# 답만 하면 되는 지시는 대조와 답을 한 번에(차례 하나로 끝난다 — 답은 대조를 통과했을 때만 나간다):
#   python verify.py --reply "#3 지금 빌드 중입니다." <<'EOF'
#   [음성 지시 #3 a1b2c3] 빌드 어디까지 됐는지 물어봐 줘
#   EOF
# 일을 맡긴 뒤의 답(진행·끝 보고)은 대조를 통과한 번호에만 보낼 수 있다:
#   python verify.py --report 3 <<'EOF'
#   #3 빌드가 끝났습니다.
#   EOF
# 또는 메시지를 파일로:  python verify.py --file 메시지.txt [--reply "…"]
# 서버가 같은 PC 에 떠 있어야 한다(127.0.0.1). 암호는 설정 폴더의 pin 파일에서 읽는다(VOICE_BRIDGE_CONF · VOICE_BRIDGE_PORT 를 서버와 같게).
# 서버에 바로 보낸 답은 화면에 바로 뜬다. 같은 답을 SendMessage 로도 보내면 서버가 겹친 것을 버린다.
import sys, os, re, json, urllib.request, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
CONF = Path(os.environ.get("VOICE_BRIDGE_CONF") or Path.home() / ".config" / "voice-bridge")
PORT = int(os.environ.get("VOICE_BRIDGE_PORT", "8787"))
FIRST = re.compile(r"\A\s*\[음성 지시 #(\d+) ([0-9a-f]{6})\]")

def opt(argv, name):
    if name not in argv: return None
    i = argv.index(name)
    if i + 1 >= len(argv): raise SystemExit(f"{name} 뒤에 값이 없음")
    return argv[i + 1]

def post(path, data, pin):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(data).encode("utf-8"),
                                 headers={"X-Pin": pin, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read())
        except Exception: return {"error": f"HTTP {e.code}"}

def main(argv):
    try: pin = (CONF / "pin").read_text(encoding="ascii").strip()
    except OSError: print("서버 설정을 못 찾음(pin) — 실행하지 않음"); return 3
    stdin = lambda: sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        rep_id = opt(argv, "--report")
        if rep_id is not None:   # 대조를 이미 통과한 번호의 뒤 보고
            text = stdin().strip()
            if not text: print("보고할 글이 비었음"); return 2
            res = post("/api/report", {"id": int(rep_id), "text": text}, pin)
            if res.get("ok"): print(f"보고 보냄 #{rep_id}"); return 0
            print("보고 못 보냄: " + str(res.get("error") or "알 수 없음")); return 4
        f = opt(argv, "--file"); reply = opt(argv, "--reply")
        msg = Path(f).read_text(encoding="utf-8") if f else stdin()
        m = FIRST.match(msg)
        if not m: print("거절: 첫 줄이 [음성 지시 #번호 코드] 꼴이 아님"); return 4
        rid = int(m.group(1))
        res = post("/api/verify", {"id": rid, "code": m.group(2), "text": msg[m.end():]}, pin)
        if not res.get("ok"): print("거절: " + str(res.get("error") or "알 수 없음")); return 4
        if reply is None: print(f"확인됨 #{rid}"); return 0
        r2 = post("/api/report", {"id": rid, "text": reply}, pin)
        if r2.get("ok"): print(f"확인됨 #{rid} · 보고 보냄"); return 0
        print(f"확인됨 #{rid} · 보고 못 보냄({r2.get('error')}) — SendMessage 로 답할 것"); return 0
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"서버에 못 닿음({type(e).__name__}) — 실행하지 않음"); return 3

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
