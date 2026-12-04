"""Password lock + users with permissions (passwords kept as plain text on purpose).

Lock OFF: everybody may see and edit everything (managing users still needs an admin login).
Lock ON : (the default) without login you can make bills / entries and see + edit only what you made in
          this browser tab. Logging in (username + password) adds the permissions of that user.
Each browser tab sends its own random id (sessionStorage) in the X-Tab header (or ?t= on PDF links),
so closing the tab ends the session. Users + lock state live in backup/ (backed up with the data).
"""
import json
import uuid

from flask import Blueprint, g, jsonify, render_template, request

from paths import BACKUP

OUT = BACKUP  # the data folder (see paths.py)
SETTINGS = OUT / "settings.json"
USERS = OUT / "users.json"

# one permission = one thing. Everybody (even without login) may always create bills and entries.
PERMS = {
    "history_view": "ดูประวัติซ่อมของทุกคน (รถ ลูกค้า รายการ ไม่มีจำนวนเงิน)",
    "bills_view": "ดูจำนวนเงินในใบเสร็จของทุกคน และเปิด PDF",
    "bills_edit": "แก้ไข / ลบใบเสร็จของคนอื่น",
    "acc_view": "ดูรายรับ-รายจ่ายที่บันทึกเอง (ไม่ใช่บิล) ของทุกคน",
    "acc_edit": "แก้ไข / ลบรายรับ-รายจ่ายของคนอื่น",
    "users": "จัดการผู้ใช้ (เพิ่ม ลบ ตั้งรหัส กำหนดสิทธิ์)",
    "lock": "เปิด / ปิดระบบล็อก",
}
NEEDS = {"bills_edit": "bills_view", "bills_view": "history_view", "acc_edit": "acc_view"}  # x needs y
DATA_PERMS = ("history_view", "bills_view", "bills_edit", "acc_view", "acc_edit")
VIEW = {"bills": "bills_view", "entries": "acc_view"}
EDIT = {"bills": "bills_edit", "entries": "acc_edit"}
DEFAULT_USERS = [{"id": "boon", "name": "boon", "pw": "0811686789", "perms": list(PERMS)},
                 {"id": "nemo", "name": "nemo", "pw": "0967265685", "perms": list(PERMS)}]


def expand(p):
    """Add the permissions that the given ones depend on."""
    p = set(p)
    if "admin" in p:  # old files: "admin" meant everything
        p = set(PERMS)
    for _ in range(3):
        p |= {NEEDS[x] for x in p if x in NEEDS}
    return p & set(PERMS)

bp = Blueprint("auth", __name__)
_tabs = {}  # tab id -> {"user": user id or None, "bills": set(bill_no), "entries": set(ledger id)}


def _read_json(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(p, data):
    OUT.mkdir(exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def users():
    if not USERS.exists():
        _write_json(USERS, DEFAULT_USERS)
    return _read_json(USERS, DEFAULT_USERS)


def locked():
    return bool(_read_json(SETTINGS, {}).get("lock", True))  # locked unless an admin switched it off


def tab():
    t = request.headers.get("X-Tab") or request.args.get("t") or ""
    if not t or len(t) > 64:
        return {"user": None, "bills": set(), "entries": set()}  # throwaway: sees nothing
    return _tabs.setdefault(t, {"user": None, "bills": set(), "entries": set()})


def current_user():
    uid = tab()["user"]
    return next((u for u in users() if u["id"] == uid), None) if uid else None


def perms():
    if "perms" not in g:  # computed once per request
        g.perms = _perms()
    return g.perms


def _perms():
    u = current_user()
    p = expand(u["perms"]) if u else set()
    if not locked():
        p |= set(DATA_PERMS)  # unlocked: everybody sees all data (users / lock still need a login)
    return p


def _own(perm):
    """Permission the logged-in user really has (not granted by an unlocked system)."""
    u = current_user()
    return bool(u) and perm in expand(u["perms"])


def visible(kind):
    """None = may see all rows of this kind ('bills' / 'entries'), else the set of own keys."""
    return None if VIEW[kind] in perms() else tab()[kind]


def visible_history():
    """Bills shown in search (car / customer / items): None = all, else own bill_nos."""
    return None if "history_view" in perms() else tab()["bills"]


def can_view(kind, key):
    return VIEW[kind] in perms() or key in tab()[kind]


def can_edit(kind, key):
    return EDIT[kind] in perms() or key in tab()[kind]


def remember(kind, key):
    tab()[kind].add(key)


def _find(name, pw):
    name, pw = str(name or "").strip().lower(), str(pw or "").strip()
    return next((u for u in users() if pw and u["name"].lower() == name and u["pw"] == pw), None)


def _status():
    g.pop("perms", None)  # login / logout / lock may have just changed them
    u, p = current_user(), perms()
    return jsonify(lock=locked(), user=u and u["name"], perms=sorted(p), names=PERMS,
                   limited={**{k: VIEW[k] not in p for k in VIEW}, "history": "history_view" not in p})


def _err(msg, code=400):
    return jsonify(error=msg), code


# ---------- session ----------
@bp.get("/api/auth")
def status():
    return _status()


@bp.post("/api/auth/login")
def login():
    f = request.get_json() or {}
    u = _find(f.get("name"), f.get("pw"))
    if not u:
        return _err("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", 403)
    tab()["user"] = u["id"]
    return _status()


@bp.post("/api/auth/logout")
def logout():
    tab()["user"] = None
    return _status()


@bp.post("/api/auth/lock")
def set_lock():
    if not _own("lock"):
        return _err("คุณไม่มีสิทธิ์เปิด / ปิดระบบล็อก", 403)
    _write_json(SETTINGS, {"lock": bool((request.get_json() or {}).get("on"))})
    return _status()


@bp.post("/api/auth/password")
def change_password():
    """Change your own password."""
    f, u = request.get_json() or {}, current_user()
    if not u:
        return _err("กรุณาเข้าสู่ระบบก่อน", 403)
    if str(f.get("old", "")).strip() != u["pw"]:
        return _err("รหัสผ่านเดิมไม่ถูกต้อง")
    return _set_pw(u["id"], f.get("new"))


def _pw_problem(pw, uid):
    return "รหัสผ่านต้องมีอย่างน้อย 4 ตัว" if len(pw) < 4 else None


def _set_pw(uid, pw):
    pw = str(pw or "").strip()
    bad = _pw_problem(pw, uid)
    if bad:
        return _err(bad)
    all_u = users()
    for u in all_u:
        if u["id"] == uid:
            u["pw"] = pw
    _write_json(USERS, all_u)
    return jsonify(ok=True)


# ---------- user management (admin only) ----------
def _is_admin():
    return _own("users")


@bp.get("/users")
def users_page():
    return render_template("users.html", active="users")


@bp.get("/api/users")
def list_users():
    if not _is_admin():
        return _err("คุณไม่มีสิทธิ์จัดการผู้ใช้", 403)
    return jsonify(users=[{"id": u["id"], "name": u["name"], "perms": sorted(expand(u["perms"]))} for u in users()],
                   names=PERMS, needs=NEEDS, me=tab()["user"])


@bp.post("/api/users")
def save_user():
    if not _is_admin():
        return _err("คุณไม่มีสิทธิ์จัดการผู้ใช้", 403)
    f = request.get_json() or {}
    name = str(f.get("name", "")).strip()
    p = sorted(expand(f.get("perms", [])))
    if not name:
        return _err("กรุณาใส่ชื่อผู้ใช้")
    all_u = users()
    u = next((x for x in all_u if x["id"] == f.get("id")), None)
    if any(x["name"].lower() == name.lower() and x is not u for x in all_u):
        return _err("ชื่อผู้ใช้นี้มีอยู่แล้ว กรุณาใช้ชื่ออื่น")
    pw = str(f.get("pw", "")).strip()
    if u is None and not pw:
        return _err("กรุณาตั้งรหัสผ่าน")
    if u and u["id"] == tab()["user"] and "users" not in p:
        return _err("ไม่สามารถถอดสิทธิ์จัดการผู้ใช้ของตัวเองได้")
    if pw:
        bad = _pw_problem(pw, u and u["id"])
        if bad:
            return _err(bad)
    if u is None:
        u = {"id": uuid.uuid4().hex[:8]}
        all_u.append(u)
    u.update(name=name, perms=p, **({"pw": pw} if pw else {}))
    _write_json(USERS, all_u)
    return jsonify(ok=True)


@bp.delete("/api/users/<uid>")
def delete_user(uid):
    if not _is_admin():
        return _err("คุณไม่มีสิทธิ์จัดการผู้ใช้", 403)
    if uid == tab()["user"]:
        return _err("ไม่สามารถลบตัวเองได้")
    _write_json(USERS, [u for u in users() if u["id"] != uid])
    return jsonify(ok=True)
