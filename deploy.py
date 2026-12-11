"""AI 관상 판독기 — 올리기 (버전 자동 찍기 + GitHub 업로드)

사람이 캐시를 비우거나 버전 숫자를 올릴 필요가 없게 만드는 스크립트입니다.

하는 일
  1) index.html 과 sw.js 의 내용을 합쳐 지문(해시)을 냅니다.
  2) 그 지문을 index.html 의 BUILD 와 sw.js 의 V 에 찍습니다.
     -> V 가 바뀌면 전시장 기계에 저장돼 있던 낡은 파일이 통째로 지워지고 새로 받습니다.
  3) 내용이 바뀐 파일만 GitHub 에 올립니다 (gh CLI 를 씁니다).

쓰는 법
  python deploy.py              # index.html, sw.js 만 (가장 흔한 경우)
  python deploy.py all          # README.md, CLAUDE.md, og.png, voice/*.mp3 까지 전부
  python deploy.py stamp        # 버전만 찍고 올리지는 않음 (로컬 확인용)
  python deploy.py index.html   # 파일을 직접 지정
"""

import base64
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

REPO = "nahk227/gwansang-machine"
BRANCH = "main"
ROOT = pathlib.Path(__file__).resolve().parent

DEFAULT = ["index.html", "sw.js"]
EXTRA = ["README.md", "CLAUDE.md", "og.png", "CNAME"]

BUILD_RE = re.compile(r"(const BUILD=')[^']*(')")
V_RE = re.compile(r"(const V = 'gwansang-)[^']*(')")


try:  # 윈도우 명령창에서 한글이 깨지지 않게
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def log(msg):
    print(msg, flush=True)


def stamp_version():
    """index.html + sw.js 내용으로 버전 문자열을 만들어 두 파일에 찍습니다."""
    idx_p, sw_p = ROOT / "index.html", ROOT / "sw.js"
    idx = idx_p.read_text(encoding="utf-8")
    sw = sw_p.read_text(encoding="utf-8")

    # 지문을 낼 때는 버전 줄 자체를 비워둡니다 (자기 자신을 포함하면 값이 돌고 돌기 때문)
    bare = BUILD_RE.sub(r"\1\2", idx) + V_RE.sub(r"\1\2", sw)
    h = hashlib.sha1(bare.encode("utf-8")).hexdigest()[:6]
    ver = time.strftime("%y%m%d") + "-" + h

    new_idx = BUILD_RE.sub(lambda m: m.group(1) + ver + m.group(2), idx)
    new_sw = V_RE.sub(lambda m: m.group(1) + ver + m.group(2), sw)

    if BUILD_RE.search(idx) is None:
        log("!! index.html 에서 BUILD 줄을 못 찾았습니다")
    if V_RE.search(sw) is None:
        log("!! sw.js 에서 V 줄을 못 찾았습니다")

    if new_idx != idx:
        idx_p.write_text(new_idx, encoding="utf-8")
    if new_sw != sw:
        sw_p.write_text(new_sw, encoding="utf-8")
    log("version  " + ver)
    return ver


def gh(args, data=None):
    cmd = ["gh", "api"] + args
    r = subprocess.run(cmd, input=data, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout or ""), (r.stderr or "")


def remote_sha(path):
    """GitHub 에 있는 그 파일의 blob sha. 없으면 None."""
    code, out, _ = gh([f"repos/{REPO}/contents/{path}?ref={BRANCH}"])
    if code != 0:
        return None
    try:
        return json.loads(out).get("sha")
    except Exception:
        return None


def local_sha(raw: bytes):
    """git blob sha — 내용이 같은지 비교해서 쓸데없는 업로드를 건너뜁니다."""
    head = b"blob " + str(len(raw)).encode() + b"\0"
    return hashlib.sha1(head + raw).hexdigest()


def upload(path, ver):
    f = ROOT / path
    if not f.exists():
        log(f"skip  {path}  (파일 없음)")
        return True
    raw = f.read_bytes()
    rsha = remote_sha(path)
    if rsha and rsha == local_sha(raw):
        log(f"same  {path}")
        return True

    body = {
        "message": f"{path} 갱신 ({ver})",
        "content": base64.b64encode(raw).decode(),
        "branch": BRANCH,
    }
    if rsha:
        body["sha"] = rsha
    code, _, err = gh(
        ["-X", "PUT", f"repos/{REPO}/contents/{path}", "--input", "-"],
        data=json.dumps(body),
    )
    if code == 0:
        log(f"OK    {path}  ({len(raw)/1024:.0f} KB)")
        return True
    log(f"FAIL  {path}\n      {err.strip()[:300]}")
    return False


def main():
    args = sys.argv[1:]
    ver = stamp_version()
    if args and args[0] == "stamp":
        log("버전만 찍었습니다. 올리지 않았습니다.")
        return 0

    if args and args[0] == "all":
        files = DEFAULT + EXTRA + sorted(
            str(p.relative_to(ROOT)).replace("\\", "/") for p in (ROOT / "voice").glob("*.mp3")
        )
    elif args:
        files = args
    else:
        files = DEFAULT

    ok = True
    for p in files:
        ok = upload(p, ver) and ok

    log("")
    if ok:
        log("done. 1-2분 뒤 반영됩니다:")
        log(f"  https://nahk227.github.io/gwansang-machine/?v={ver}")
        log("전시장 기계는 30분 안에 스스로 새 버전으로 갈아탑니다 (대기 화면일 때).")
    else:
        log("일부 파일이 실패했습니다. 위 FAIL 줄을 확인하세요.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
