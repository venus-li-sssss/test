#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ikotek 智能项目管理平台（smartproject.ikotek.com）CLI。

登录链路（两步换 token，2026-12-10 HAR + 前端 JS 验证）：
  1) POST https://sso-web.ikotek.com/api/uaa/oauth/token  表单
     grant_type=password&username&password(RSA PKCS#1 v1.5 加密)&scope=ui
     &client_id=quectel&client_secret=quectel&auth_type=rsa_area
     -> access_token (UUID, expires_in 43199)
  2) POST https://smartproject.ikotek.com/api/v1/auth/sso-login
     {"sso_token":"bearer<UUID>"} -> 平台 JWT (access ~2天 / refresh ~7天)
  3) 业务接口 /api/v1/* 统一 Authorization: Bearer <JWT>，401 自动重登。

凭据解析: --user/--pass > env IKOTEK_USER/IKOTEK_PASS > ~/.ikotek/account.json
token 缓存: ~/.ikotek/smartproject_token.json
"""
import argparse
import json
import os
import sys
import time
from datetime import date, timedelta
from urllib.parse import urlparse

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    import requests
    import urllib3
    urllib3.disable_warnings()
except ImportError:
    print("ERROR: 需要 requests: pip install requests", file=sys.stderr)
    sys.exit(3)

BASE = "https://smartproject.ikotek.com"
SSO = "https://sso-web.ikotek.com"
CONF_DIR = os.path.join(os.path.expanduser("~"), ".ikotek")
ACCOUNT_FILE = os.path.join(CONF_DIR, "account.json")
TOKEN_FILE = os.path.join(CONF_DIR, "smartproject_token.json")
INSECURE = os.environ.get("IKOTEK_INSECURE") == "1"

# SSO 登录 RSA 公钥（2048bit, JSEncrypt pkcs1 / PKCS#1 v1.5）。
# 来源: sso-web.ikotek.com 前端 Login.5097b68e.js（2026-12-10 提取）。
# 若登录报 RSA/解密错误可能密钥轮换：去 Login.js 里搜 "MIIBIjAN" 换新值。
SSO_RSA_PUBLIC_KEY = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAre5YnMJtO+gtwkeeq07f5UfywHM2"
    "LQ5T4jzVzYUYJOQN0AUAYkmoIt7rIfAN6q5nEby3zupXznBo/Y5SsRtXDoG53xHucpqE5SXD"
    "4J6kNnxj+JjecQ7ef0ev5MTOb+eREybymosgs7xr/eprv2O4GmipUwXVTWusbL/xjPzfP603"
    "JGz/r6xR94k5K8NXqHLQVBKURa5QK3x9sUyX5ZxYop6llF3BdkIafB8aERw5iJa7i8fFK6Um"
    "IbhGQ8rLYYGj61229NayMgIuWJ3SGmUWWq0RyCEjt96I6ZWwOqygkiEXj3PoQEmTUIxmEgrW"
    "Q5UxSHT/XDai5sbj7IueMqncPQIDAQAB"
)


def die(msg, code=1):
    print("ERROR: " + msg, file=sys.stderr, flush=True)
    sys.exit(code)


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _pem_wrap(b64key):
    if "-----BEGIN" in b64key:
        return b64key
    body = "\n".join(b64key[i:i + 64] for i in range(0, len(b64key), 64))
    return "-----BEGIN PUBLIC KEY-----\n%s\n-----END PUBLIC KEY-----" % body


def rsa_encrypt(text, b64key=None):
    from Crypto.Cipher import PKCS1_v1_5
    from Crypto.PublicKey import RSA
    key = RSA.import_key(_pem_wrap(b64key or SSO_RSA_PUBLIC_KEY))
    return base64_str(PKCS1_v1_5.new(key).encrypt(text.encode("utf-8")))


def base64_str(b):
    import base64
    return base64.b64encode(b).decode("ascii")


def request_json(method, url, headers=None, json_body=None, params=None, form=None, timeout=60):
    kw = {"headers": dict(headers or {}), "params": params, "timeout": timeout}
    if json_body is not None:
        kw["json"] = json_body
    if form is not None:
        kw["data"] = form
    try:
        r = requests.request(method, url, verify=not INSECURE, **kw)
    except requests.exceptions.SSLError:
        r = requests.request(method, url, verify=False, **kw)
    try:
        return r, r.json()
    except ValueError:
        die("HTTP %s 非 JSON 响应: %s" % (r.status_code, r.text[:200]))


def resolve_creds(args):
    user = getattr(args, "user", None) or os.environ.get("IKOTEK_USER")
    pw = getattr(args, "password", None) or os.environ.get("IKOTEK_PASS")
    from_file = False
    if not user or not pw:
        acc = load_json(ACCOUNT_FILE) or {}
        user = user or acc.get("username")
        pw = pw or acc.get("password")
        from_file = bool(user and pw)
    return user, pw, from_file


def sso_login(user, pw):
    """两步登录：SSO token -> 平台 JWT。返回 dict(jwt, refresh, user)。"""
    from urllib.parse import unquote
    enc_pw = rsa_encrypt(pw)
    r, j = request_json(
        "POST", SSO + "/api/uaa/oauth/token",
        headers={"content-type": "application/x-www-form-urlencoded",
                 "Accept-Language": "zh-cn"},
        form={"grant_type": "password", "username": user, "password": enc_pw,
              "scope": "ui", "client_id": "quectel", "client_secret": "quectel",
              "auth_type": "rsa_area"},
    )
    data = j.get("data") if isinstance(j.get("data"), dict) else j
    at = data.get("access_token") if data else None
    if j.get("code") not in (0, None, "0") or not at:
        die("SSO 登录失败: " + json.dumps(j, ensure_ascii=False)[:300] +
            "（账号/密码错或 RSA 公钥轮换）")
    sso_token = str(data.get("token_type", "") or "") + str(at)
    r2, j2 = request_json(
        "POST", BASE + "/api/v1/auth/sso-login",
        headers={"content-type": "application/json"},
        json_body={"sso_token": sso_token},
    )
    if r2.status_code != 200 or not (j2.get("access_token") or {}).get("access_token"):
        die("sso-login 失败 HTTP %s: %s" % (r2.status_code, json.dumps(j2, ensure_ascii=False)[:300]))
    return {
        "jwt": j2["access_token"]["access_token"],
        "jwt_expires_at": j2["access_token"].get("expires_at"),
        "refresh": (j2.get("refresh_token") or {}).get("refresh_token"),
        "refresh_expires_at": (j2.get("refresh_token") or {}).get("expires_at"),
        "user": j2.get("user", {}),
        "ts": time.time(),
    }


class Client:
    def __init__(self, args):
        self.args = args
        self.user, self.pw, self.from_file = resolve_creds(args)
        self.jwt = None

    def ensure_auth(self):
        if self.jwt:
            return
        if not self.user or not self.pw:
            die("缺少 ikotek 账号/密码：请提供 --user/--pass（会自动保存到 %s），"
                "或先在对话中向用户索要账号密码后执行 login 子命令。" % ACCOUNT_FILE, 2)
        cached = load_json(TOKEN_FILE) or {}
        if cached.get("user") == self.user and cached.get("jwt"):
            self.jwt = cached["jwt"]
            r, j = self.raw("GET", "/api/v1/auth/me")
            if r.status_code == 200:
                return
            self.jwt = None
        res = sso_login(self.user, self.pw)
        self.jwt = res["jwt"]
        save_json(TOKEN_FILE, dict(res, user=self.user))
        if not self.from_file and getattr(self.args, "user", None):
            save_json(ACCOUNT_FILE, {"username": self.user, "password": self.pw})
            print("[已保存账号到 %s，下次免输入]" % ACCOUNT_FILE, file=sys.stderr)

    def raw(self, method, path, body=None, params=None):
        return request_json(
            method, BASE + path,
            headers={"Authorization": "Bearer " + (self.jwt or ""),
                     "content-type": "application/json"},
            json_body=body, params=params)


def out(j, max_chars=None):
    s = json.dumps(j, ensure_ascii=False, indent=2, default=str)
    if max_chars and len(s) > max_chars:
        s = s[:max_chars] + "\n...<截断，共 %d 字符>" % len(s)
    print(s)


def default_search_window():
    return date.today() - timedelta(days=365), date.today()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--user", help="ikotek 账号（邮箱）")
    ap.add_argument("--password", help="ikotek 密码（勿写入 skill 目录）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("login", help="登录测试（并缓存 token）")
    sub.add_parser("me", help="当前用户信息")
    sub.add_parser("briefing", help="工作台简报")
    sub.add_parser("my", help="我的任务/待办/关注总览（workbench/me）")
    sub.add_parser("filters", help="筛选字典：阶段/状态/项目经理/产品线")

    p = sub.add_parser("projects", help="项目检索（projects/search）")
    p.add_argument("--name", default="")
    p.add_argument("--number", default="")
    p.add_argument("--category", default="ALL")
    p.add_argument("--status", nargs="*", default=[])
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--from", dest="frm", default=None, help="立项起始日 YYYY-MM-DD")
    p.add_argument("--to", dest="to", default=None, help="立项截止日 YYYY-MM-DD")

    for name, path in [
        ("tasks", "/api/v1/dashboard/projects/tasks"),
        ("req", "/api/v1/dashboard/projects/requirements"),
        ("members", "/api/v1/dashboard/projects/members"),
        ("stages", "/api/v1/dashboard/projects/stages"),
        ("documents", "/api/v1/dashboard/projects/documents"),
    ]:
        p = sub.add_parser(name, help="POST %s（body={project_id}）" % path)
        p.add_argument("--project", required=True, help="项目 UUID（projects 查 items[].id）")

    p = sub.add_parser("hw-tests", help="硬件测试送测单列表（JIRA 来源）")
    p.add_argument("--type", default="硬测送测单")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--limit", type=int, default=20)

    p = sub.add_parser("hw-trials", help="试产单列表")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--limit", type=int, default=20)

    p = sub.add_parser("meetings", help="会议纪要列表")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--limit", type=int, default=20)

    sub.add_parser("jira-follows", help="我关注的 JIRA")
    sub.add_parser("jira-persona", help="JIRA 角色信息")
    sub.add_parser("pms-groups", help="飞书群绑定列表")

    p = sub.add_parser("pms", help="GET 项目 PMS 绑定详情")
    p.add_argument("--project", required=True)

    p = sub.add_parser("api", help="通用透传：任意 /api/v1 接口")
    p.add_argument("--method", default="GET", choices=["GET", "POST", "PUT", "DELETE", "PATCH"])
    p.add_argument("--path", required=True, help="如 /api/v1/dashboard/jira/persona")
    p.add_argument("--body", default="", help="JSON 字符串，POST/PUT 用")
    p.add_argument("--param", action="append", default=[], help="k=v，GET 查询参数，可多次")

    ap.add_argument("--max-chars", type=int, default=6000, help="输出截断长度（0=不限）")
    args = ap.parse_args()

    if args.cmd == "login":
        c = Client(args)
        res = sso_login(c.user, c.pw)
        save_json(TOKEN_FILE, dict(res, user=c.user))
        if not c.from_file and getattr(args, "user", None):
            save_json(ACCOUNT_FILE, {"username": c.user, "password": c.pw})
            print("[已保存账号到 %s]" % ACCOUNT_FILE, file=sys.stderr)
        out({"ok": True, "user": res["user"],
             "jwt_expires_at": res["jwt_expires_at"]}, args.max_chars)
        return

    c = Client(args)
    c.ensure_auth()
    method, path, body, params = "GET", "", None, None

    if args.cmd == "me":
        path = "/api/v1/auth/me"
    elif args.cmd == "briefing":
        method, path, body = "POST", "/api/v1/dashboard/workbench/briefing", {}
    elif args.cmd == "my":
        method, path, body = "POST", "/api/v1/dashboard/workbench/me", {}
    elif args.cmd == "filters":
        method, path, body = "POST", "/api/v1/dashboard/workbench/filters", {}
    elif args.cmd == "projects":
        frm, to = args.frm, args.to
        if not frm or not to:
            d1, d2 = default_search_window()
            frm, to = frm or d1.isoformat(), to or d2.isoformat()
        method = "POST"
        path = "/api/v1/dashboard/projects/search"
        body = {"category": args.category, "project_name": args.name,
                "project_number": args.number, "project_status": args.status,
                "project_manager": [], "product_line": [], "project_type": [],
                "offset": args.offset, "limit": args.limit,
                "project_initiation_from": frm, "project_initiation_to": to}
    elif args.cmd in ("tasks", "req", "members", "stages", "documents"):
        method = "POST"
        path = {"tasks": "/api/v1/dashboard/projects/tasks",
                "req": "/api/v1/dashboard/projects/requirements",
                "members": "/api/v1/dashboard/projects/members",
                "stages": "/api/v1/dashboard/projects/stages",
                "documents": "/api/v1/dashboard/projects/documents"}[args.cmd]
        body = {"project_id": args.project}
    elif args.cmd == "hw-tests":
        method = "POST"
        path = "/api/v1/dashboard/projects/hardware/tests"
        body = {"offset": args.offset, "limit": args.limit, "type": args.type}
    elif args.cmd == "hw-trials":
        method = "POST"
        path = "/api/v1/dashboard/projects/hardware/trials"
        body = {"offset": args.offset, "limit": args.limit}
    elif args.cmd == "meetings":
        method = "POST"
        path = "/api/v1/dashboard/projects/meetings/list"
        body = {"offset": args.offset, "limit": args.limit}
    elif args.cmd == "jira-follows":
        path = "/api/v1/dashboard/jira/follows"
    elif args.cmd == "jira-persona":
        path = "/api/v1/dashboard/jira/persona"
    elif args.cmd == "pms-groups":
        path = "/api/v1/dashboard/pms-bindings/groups"
    elif args.cmd == "pms":
        path = "/api/v1/dashboard/pms-bindings/projects/" + args.project
    elif args.cmd == "api":
        method = args.method
        path = args.path if args.path.startswith("/") else "/" + args.path
        if args.body:
            body = json.loads(args.body)
        if args.param:
            params = dict(kv.split("=", 1) for kv in args.param)

    r, j = c.raw(method, path, body, params)
    if r.status_code == 401:
        # token 失效：强制重登一次
        c.jwt = None
        os.remove(TOKEN_FILE) if os.path.exists(TOKEN_FILE) else None
        res = sso_login(c.user, c.pw)
        c.jwt = res["jwt"]
        save_json(TOKEN_FILE, dict(res, user=c.user))
        r, j = c.raw(method, path, body, params)
    if r.status_code >= 400:
        die("HTTP %s %s %s: %s" % (r.status_code, method, path, json.dumps(j, ensure_ascii=False)[:300]))
    out(j, args.max_chars)


if __name__ == "__main__":
    main()
