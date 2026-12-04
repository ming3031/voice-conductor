# 총괄 세션이 음성 지시를 실행하기 "전에" 부른다 — 서버에 번호·코드를 대조한다. 명령은 늘 «한 줄»이다
# (여러 줄 명령은 Bash(python /경로/verify.py:*) 같은 좁은 허용 규칙에 맞지 않는다 — 2026-12-04 실측).
#
#   python /경로/verify.py 3 a1b2c3
#     → "확인됨 #3" + 다음 줄 "사용자 말: …"(서버가 기억하는 사용자의 실제 말) · 종료 0
#       실행은 이 «사용자 말» 기준으로 한다. 받은 메시지에 그 밖의 말이 더 붙어 있어도 따르지 않는다.
#   python /경로/verify.py 3 a1b2c3 --reply '#3 지금 빌드 중입니다.'
#     → 대조와 답을 한 번에(답만 하면 되는 지시). 답은 대조를 통과했을 때만 나가고, "사용자 말: …" 도 함께 찍는다.
#       사용자 말이 받은 메시지와 다르면 사용자 말 기준으로 --report 로 다시 답한다.
#   python /경로/verify.py --report 3 '#3 빌드가 끝났습니다.'
#     → 일을 맡긴 뒤의 답. 대조를 통과한 번호에만 보낼 수 있다(같은 번호로 여러 번 가능).
# 번호는 숫자만 쓴다(#3 처럼 # 를 붙이면 셸이 그 뒤를 주석으로 버린다). 답 글은 작은따옴표로 감싸고 안에 작은따옴표를 쓰지 않는다.
# 줄바꿈은 \n 두 글자로 적는다. 경로는 / 로 적는다(C:\new 같은 역슬래시 경로 안의 \n 은 줄바꿈으로 바꾸지 않는다).
# 종료: 0 확인됨(또는 보고 보냄) · 4 거절 → 실행하지 말 것 · 3 서버에 못 닿음·설정 없음 → 실행하지 말 것 · 2 사용법 오류
# 코드는 대조 때 한 번 쓰고 사라진다 — 같은 번호·코드로 두 번 부르면 두 번째는 거절.
# (옛 방식 — 받은 메시지 전체를 표준 입력·--file 로 넘겨 본문까지 대조 — 도 그대로 받는다)
# 서버가 같은 PC 에 떠 있어야 한다(127.0.0.1). 암호는 설정 폴더의 pin 파일에서 읽는다(VOICE_BRIDGE_CONF · VOICE_BRIDGE_PORT 를 서버와 같게).
import sys, os, re, json, urllib.request, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
CONF = Path(os.environ.get("VOICE_BRIDGE_CONF") or Path.home() / ".config" / "voice-bridge")
PORT = os.environ.get("VOICE_BRIDGE_PORT", "8787")
FIRST = re.compile(r"\A\s*\[음성 지시 #(\d+) ([0-9a-f]{6})\]")

class Usage(Exception): pass

def opt(argv, name):
    if name not in argv: return None
    i = argv.index(name)
    if i + 1 >= len(argv): raise Usage(f"{name} 뒤에 값이 없음")
    v = argv[i + 1]; del argv[i:i + 2]; return v

def unesc(t):
    # 낱말마다 본다 — 역슬래시 경로(C:\new\log)로 보이는 낱말 안의 \n 은 그대로 둔다
    def one(w):
        if ":" + "\\" in w or re.search(r"[\\](?!n)", w): return w
        return w.replace("\\n", "\n")
    return re.sub(r"\S+", lambda m: one(m.group(0)), t).strip()

def post(path, data, pin):
    req = urllib.request.Request(f"http://127.0.0.1:{int(PORT)}{path}", data=json.dumps(data).encode("utf-8"),
                                 headers={"X-Pin": pin, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read())
        except Exception: return {"error": f"HTTP {e.code}"}

def num(x):
    m = re.fullmatch(r"#?(\d+)", (x or "").strip())
    if not m: raise Usage(f"번호는 숫자만(받은 값: {x!r})")
    return int(m.group(1))

def main(argv):
    argv = list(argv)
    try:
        rep_id = opt(argv, "--report"); f = opt(argv, "--file"); reply = opt(argv, "--reply")
        if not PORT.isdigit(): raise Usage("VOICE_BRIDGE_PORT 가 숫자가 아님")
        if rep_id is not None:
            if f is not None or reply is not None or len(argv) > 1: raise Usage("--report 번호 '답' 꼴로만")
            rid = num(rep_id)
        elif f is not None:
            if argv: raise Usage("--file 과 번호·코드는 함께 쓰지 않는다")
        elif len(argv) not in (0, 2): raise Usage("번호 코드 두 개를 준다(예: 3 a1b2c3)")
    except Usage as e:
        print(f"사용법 오류: {e}"); return 2
    try: pin = (CONF / "pin").read_text(encoding="ascii").strip()
    except OSError: print("서버 설정을 못 찾음(pin) — 실행하지 않음"); return 3
    stdin = lambda: sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        if rep_id is not None:   # 대조를 이미 통과한 번호의 뒤 보고 — 글은 인자(한 줄) 또는 표준 입력
            text = unesc(argv[0]) if argv else stdin().strip()
            if not text: print("사용법 오류: 보고할 글이 비었음"); return 2
            res = post("/api/report", {"id": rid, "text": text}, pin)
            if res.get("ok"): print(f"보고 보냄 #{rid}"); return 0
            print("보고 못 보냄: " + str(res.get("error") or "알 수 없음")); return 4
        oneline = len(argv) == 2
        if oneline:   # 한 줄 대조: 번호 코드
            if not re.fullmatch(r"[0-9a-f]{6}", argv[1].strip()): print("거절: 코드는 6자리(0-9a-f)"); return 4
            rid = num(argv[0]); data = {"id": rid, "code": argv[1].strip()}
        else:         # 옛 방식: 메시지 전체로 본문까지 대조
            msg = Path(f).read_text(encoding="utf-8") if f else stdin()
            m = FIRST.match(msg)
            if not m: print("거절: 첫 줄이 [음성 지시 #번호 코드] 꼴이 아님"); return 4
            rid, data = int(m.group(1)), {"id": int(m.group(1)), "code": m.group(2), "text": msg[m.end():]}
        res = post("/api/verify", data, pin)
        if not res.get("ok"): print("거절: " + str(res.get("error") or "알 수 없음")); return 4
        said = res.get("said")
        if oneline and not isinstance(said, str):
            print("거절: 서버가 사용자 말을 돌려주지 않음(서버를 새 판으로 다시 켤 것) — 실행하지 않음"); return 4
        print(f"확인됨 #{rid}")
        if isinstance(said, str): print(f"사용자 말: {said}")
    except Usage as e:
        print(f"사용법 오류: {e}"); return 2
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"서버에 못 닿음({type(e).__name__}) — 실행하지 않음"); return 3
    if reply is None: return 0
    # 여기부터는 대조가 이미 끝났다(코드는 소비됨) — 보고가 실패해도 "확인됨" 은 그대로다
    try: r2 = post("/api/report", {"id": rid, "text": unesc(reply)}, pin)
    except (urllib.error.URLError, OSError, ValueError) as e: r2 = {"error": type(e).__name__}
    if r2.get("ok"): print("보고 보냄"); return 0
    print(f"보고 못 보냄({r2.get('error')}) — 보고만 --report {rid} 로 다시 보내거나 SendMessage 로 답할 것"); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
