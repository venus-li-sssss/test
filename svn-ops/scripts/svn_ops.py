#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SVN 一站式操作封装（移远 / IKOTEK ODM 库 192.168.25.180）

设计目标：agent 一条命令就能完成 下载 / 上传 / 看历史，不用手写 svn 参数，
也不踩中文路径、GBK 输出、自签证书、提交无日志这四个坑。

依赖：标准库 + 本机已安装的 svn 命令行（SlikSVN / TortoiseSVN 命令行组件）。
凭据：优先用 svn 自己的凭据缓存（%APPDATA%\\Subversion\\auth）；
      没缓存时用环境变量 SVN_USER / SVN_PASS 传入。绝不写死在本文件里。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

# ---------------------------------------------------------------- 配置

DEFAULT_REPO = os.environ.get(
    "SVN_REPO", "https://192.168.25.180/svn/ODM"
)
# 软测常用根路径（相对 repo），用于 --path 速写
PRESETS = {
    "软测": "branches/软测",
    "项目": "branches/软测/02_Project Level",
    "mob": "branches/软测/02_Project Level/01_MOB",
    "报告": "branches/软测/02_Project Level/01_MOB/QDM559/03_ProjectTest/02_SoftwareTestingReport",
}
# 工作副本登记表：本地目录 -> 远端 URL（svn info 也能查，这里只是为了跨会话记住别名）
REG_FILE = os.path.join(os.path.expanduser("~"), ".svn-ops", "registry.json")

SVN = None  # 延迟探测


def die(msg, code=1):
    sys.stderr.write("FAILED: %s\n" % msg)
    sys.exit(code)


def find_svn():
    global SVN
    if SVN:
        return SVN
    env = os.environ.get("SVN_BIN")
    cands = [env] if env else []
    cands += [
        shutil.which("svn"),
        shutil.which("svn.exe"),
        r"D:\Program Files\SlikSvn\bin\svn.exe",
        r"C:\Program Files\SlikSvn\bin\svn.exe",
        r"C:\Program Files\TortoiseSVN\bin\svn.exe",
    ]
    for c in cands:
        if c and os.path.exists(c):
            SVN = c
            return SVN
    die(
        "没找到 svn 命令行。装 SlikSvn（https://sliksvn.com/download/）"
        "或 TortoiseSVN 时勾选 command line client tools，"
        "或设环境变量 SVN_BIN 指向 svn.exe"
    )


def common_args(args):
    out = ["--non-interactive", "--trust-server-cert"]
    user = args.user or os.environ.get("SVN_USER")
    pw = args.password or os.environ.get("SVN_PASS")
    if user:
        out += ["--username", user]
    if pw:
        out += ["--password", pw, "--no-auth-cache"]
    return out


def run(argv, args, capture=True, cwd=None, check=True):
    """跑 svn，返回 (code, stdout_text)。svn 在中文 Windows 上输出 GBK。"""
    cmd = [find_svn()] + argv
    if args.dry_run:
        print("[dry-run] " + " ".join(repr(a) for a in cmd))
        return 0, ""
    p = subprocess.run(
        cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    text = decode(p.stdout)
    code = p.returncode
    if check and code != 0:
        die_out(text)
    if text and capture:
        sys.stdout.write(text)
    return code, text


def die_out(text):
    sys.stderr.write(text)
    if re.search(r"E170001|E215004|Authorization failed|凭证", text):
        die(
            "SVN 认证失败。本机凭据缓存里没有这台服务器的账号："
            "先手动跑一次 `svn list %s` 输入账号密码（之后就一直免密），"
            "或设环境变量 SVN_USER / SVN_PASS。" % DEFAULT_REPO,
            2,
        )
    if "E195020" in text or "is out of date" in text:
        die("版本冲突（out of date），先 update 再提交：" + text.strip()[:200])
    sys.exit(1)


def decode(b):
    if not b:
        return ""
    for enc in ("utf-8", "gbk", "cp936"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


# ---------------------------------------------------------------- URL 处理


def quote_url(url):
    """远端 URL 里的中文/空格要按段编码。已经是 %XX 形式的保持不动。"""
    if "://" not in url:
        return url
    head, rest = url.split("://", 1)
    host, _, path = rest.partition("/")
    segs = []
    for s in path.split("/"):
        # 先解一遍，避免二次编码（%E8%BD%AF -> 软 -> 再编码回原样）
        s = urllib.parse.unquote(s)
        segs.append(urllib.parse.quote(s.encode("utf-8")))
    return "%s://%s/%s" % (head, host, "/".join(segs))


def remote(target, repo=None):
    """把 --path/--url 参数解析成完整远端 URL。"""
    repo = (repo or DEFAULT_REPO).rstrip("/")
    if target:
        if "://" in target:
            return quote_url(target)
        # 预设别名：整段命中，或 "别名/子路径" 前缀命中
        key = target.strip("/")
        low = key.lower()
        if key in PRESETS:
            key = PRESETS[key]
        elif low in PRESETS:
            key = PRESETS[low]
        else:
            for name, val in PRESETS.items():
                for pre in (name + "/", name.lower() + "/"):
                    if key.startswith(pre):
                        key = val + "/" + key[len(pre):]
                        break
                else:
                    continue
                break
        return quote_url(repo + "/" + key.lstrip("/"))
    return quote_url(repo)


def load_reg():
    try:
        with open(REG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_reg(d):
    os.makedirs(os.path.dirname(REG_FILE), exist_ok=True)
    with open(REG_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def wc_url(local):
    """读工作副本对应的远端 URL；不是工作副本返回 None。"""
    if not os.path.isdir(local):
        return None
    code, text = run(["info", "--xml", local], DryRun(False), capture=False, check=False)
    if code != 0:
        return None
    m = re.search(r"<url>(.*?)</url>", text)
    return m.group(1) if m else None


class DryRun(object):
    """给不经过 argparse 的调用兜个 dry_run=False。"""

    def __init__(self, dry=True):
        self.dry_run = dry
        self.user = None
        self.password = None


# ---------------------------------------------------------------- 子命令


def cmd_ls(a):
    url = remote(a.target, a.repo)
    print("# " + url)
    run(["list", "-v"] + common_args(a) + [url], a)


def cmd_co(a):
    url = remote(a.target, a.repo)
    local = a.local or os.path.basename(urllib.parse.unquote(url.rstrip("/").split("/")[-1]))
    if os.path.exists(local) and wc_url(local):
        print("%s 已是工作副本，执行 update" % local)
        return cmd_up(namespace_to(a, local))
    argv = ["checkout"] + common_args(a)
    if a.depth:
        argv += ["--depth", a.depth]
    if a.rev:
        argv += ["-r", a.rev]
    argv += [url, local]
    run(argv, a)
    reg = load_reg()
    reg[os.path.abspath(local)] = url
    save_reg(reg)
    print("工作目录：%s" % os.path.abspath(local))


def cmd_up(a):
    local = a.local or "."
    argv = ["update"] + common_args(a)
    if a.rev:
        argv += ["-r", a.rev]
    run(argv + [local], a)


def cmd_ci(a):
    local = a.local or "."
    if not a.message and not a.message_file:
        die("提交必须带日志：--message \"xxx\"（SVN 不允许空日志提交）")
    if a.add_first:
        run(["add", "--force", "--auto-props", local], a)
    argv = ["commit"] + common_args(a)
    if a.message_file:
        argv += ["-F", a.message_file, "--encoding", "utf-8"]
    else:
        argv += ["-m", a.message]
    argv += [local]
    run(argv, a)


def cmd_import(a):
    if not a.message:
        die("import 必须带 --message")
    url = remote(a.target, a.repo)
    argv = ["import"] + common_args(a) + ["-m", a.message, a.local, url]
    run(argv, a)


def cmd_log(a):
    target = a.local if a.local and not a.target else remote(a.target, a.repo)
    argv = ["log", "--limit", str(a.limit)] + common_args(a)
    if a.limit == 0:
        argv = ["log"] + common_args(a)
    run(argv + [target], a)


def cmd_status(a):
    run(["status"] + common_args(a) + [a.local or "."], a)


def cmd_diff(a):
    argv = ["diff"] + common_args(a)
    if a.rev:
        argv += ["-r", a.rev]
    run(argv + [a.local or "."], a)


def cmd_add(a):
    run(["add", "--force", "--auto-props"] + list(a.files), a)


def cmd_del(a):
    run(["delete", "--force"] + list(a.files), a)


def cmd_rm_remote(a):
    if not a.message:
        die("删远端文件必须带 --message")
    url = remote(a.target, a.repo)
    run(["delete", "-m", a.message] + common_args(a) + [url], a)


def cmd_mkdir(a):
    if not a.message:
        die("建远端目录必须带 --message")
    url = remote(a.target, a.repo)
    run(["mkdir", "-p", "-m", a.message] + common_args(a) + [url], a)


def cmd_cat(a):
    run(["cat"] + common_args(a) + [remote(a.target, a.repo)], a)


def cmd_info(a):
    target = a.local or (remote(a.target, a.repo) if a.target else ".")
    run(["info"] + common_args(a) + [target], a)


def cmd_upload(a):
    """把一个本地文件/目录传到 SVN 上的某个路径：没有工作副本就先 checkout 再 commit。"""
    src = a.local
    if not os.path.exists(src):
        die("本地路径不存在：%s" % src)
    url = remote(a.target, a.repo)
    parent_url = url.rsplit("/", 1)[0]
    base = urllib.parse.unquote(url.rsplit("/", 1)[1])
    wc = a.wc
    if not wc:
        reg = load_reg()
        for k, v in reg.items():
            if v.rstrip("/") == parent_url and os.path.isdir(k):
                wc = k
                break
    if not wc or not wc_url(wc):
        wc = a.wc_new or os.path.join(
            os.path.expanduser("~"), ".svn-ops", "wc",
            re.sub(r'[\\/:*?"<>|%]', "_", urllib.parse.unquote(parent_url))[-60:],
        )
        if os.path.isdir(wc) and wc_url(wc):
            pass
        else:
            os.makedirs(os.path.dirname(wc), exist_ok=True)
            run(["checkout", parent_url, wc] + common_args(a), a)
            reg = load_reg()
            reg[os.path.abspath(wc)] = parent_url
            save_reg(reg)
    # 把文件拷进工作副本
    import shutil as _sh
    dst = os.path.join(wc, base)
    dstparent = os.path.dirname(dst) or wc
    if not os.path.isdir(dstparent):
        os.makedirs(dstparent, exist_ok=True)
    if os.path.isdir(src):
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    run(["add", "--force", "--auto-props", "."], a, cwd=wc)
    msg = a.message or ("上传 %s" % base)
    run(["commit", "-m", msg, "."] + common_args(a), a, cwd=wc)
    print("已提交到：%s" % url)
    print("工作副本：%s" % os.path.abspath(wc))


def cmd_checkout_project(a):
    """按项目名快速 checkout 报告目录（软测 ODM 常用）。"""
    p = "branches/软测/02_Project Level/%s/%s" % (a.group, a.project)
    if a.sub:
        p += "/" + a.sub.strip("/")
    a.target = p
    cmd_co(a)


def cmd_reg(a):
    reg = load_reg()
    if a.forget:
        reg.pop(os.path.abspath(a.forget), None)
        save_reg(reg)
        print("已忘记 %s" % os.path.abspath(a.forget))
        return
    if not reg:
        print("（登记表为空）")
    for k, v in sorted(reg.items()):
        print("%s\n    -> %s" % (k, v))


def cmd_tree(a):
    """列远端目录树（一层层走，用于找项目/找路径）。"""
    url = remote(a.target, a.repo)
    depth = a.depth
    out = []

    def walk(u, ind):
        _, text = run(["list"] + common_args(a) + [u], a)
        for line in text.splitlines():
            if not line.strip():
                continue
            d = line.endswith("/")
            out.append(ind + urllib.parse.unquote(line.rstrip("/")))
            if d and ind.count("  ") + 1 < depth:
                walk(u + "/" + line, ind + "  ")

    walk(url, "")
    print("# " + url)
    print("\n".join(out))


def cmd_presets(a):
    print("SVN 库：%s" % DEFAULT_REPO)
    for k, v in PRESETS.items():
        print("  %-6s -> %s" % (k, v))


# argparse 需要的小工具：Namespace 转换（co 里复用 up）
def namespace_to(a, local):
    import argparse as _ap

    return _ap.Namespace(local=local, rev=None, dry_run=a.dry_run,
                         user=a.user, password=a.password)


def build():
    p = argparse.ArgumentParser(
        description="SVN 下载/上传封装（移远 ODM 库）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--repo", help="仓库根，默认 %s" % DEFAULT_REPO)
    p.add_argument("--user", help="SVN 账号（默认读系统凭据缓存）")
    p.add_argument("--password", help="SVN 密码（建议用环境变量 SVN_PASS）")
    p.add_argument("--dry-run", action="store_true", help="只打印要执行的命令")
    sub = p.add_subparsers(dest="cmd")

    def add_target(sp, need=True):
        sp.add_argument("target", nargs="?" if not need else None,
                        help="远端路径：完整 URL / 相对仓库的路径 / 预设名(软测 项目 mob 报告)")

    sp = sub.add_parser("ls", help="列远端目录")
    add_target(sp, False)
    sp.set_defaults(func=cmd_ls)

    sp = sub.add_parser("tree", help="递归列远端目录树")
    add_target(sp, False)
    sp.add_argument("--depth", type=int, default=2)
    sp.set_defaults(func=cmd_tree)

    sp = sub.add_parser("co", help="下载（checkout）远端目录到本地")
    add_target(sp, False)
    sp.add_argument("--local", help="本地目录名/路径，默认取远端最后一段")
    sp.add_argument("--depth", choices=["empty", "files", "immediates", "infinity"])
    sp.add_argument("-r", "--rev")
    sp.set_defaults(func=cmd_co)

    sp = sub.add_parser("up", help="更新工作副本")
    sp.add_argument("--local", default=".")
    sp.add_argument("-r", "--rev")
    sp.set_defaults(func=cmd_up)

    sp = sub.add_parser("ci", help="提交（上传本地改动）")
    sp.add_argument("--local", default=".")
    sp.add_argument("-m", "--message")
    sp.add_argument("--message-file", help="UTF-8 日志文件（长中文日志用这个）")
    sp.add_argument("--add-first", action="store_true", help="先 svn add 新文件再提交")
    sp.set_defaults(func=cmd_ci)

    sp = sub.add_parser("upload", help="把本地文件/目录传到远端指定路径（自动 checkout+commit）")
    sp.add_argument("local", help="本地文件或目录")
    add_target(sp)
    sp.add_argument("-m", "--message")
    sp.add_argument("--wc", help="指定已存在的父目录工作副本")
    sp.add_argument("--wc-new", help="临时工作副本放哪（默认 ~/.svn-ops/wc/...）")
    sp.set_defaults(func=cmd_upload)

    sp = sub.add_parser("import", help="把本地目录整体导入远端（远端目录须不存在）")
    sp.add_argument("local")
    add_target(sp)
    sp.add_argument("-m", "--message")
    sp.set_defaults(func=cmd_import)

    sp = sub.add_parser("log", help="看提交历史")
    add_target(sp, False)
    sp.add_argument("--local")
    sp.add_argument("-l", "--limit", type=int, default=10)
    sp.set_defaults(func=cmd_log)

    sp = sub.add_parser("st", help="看本地改动")
    sp.add_argument("--local", default=".")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("diff", help="看改动内容")
    sp.add_argument("--local", default=".")
    sp.add_argument("-r", "--rev")
    sp.set_defaults(func=cmd_diff)

    sp = sub.add_parser("add", help="把新文件纳入版本控制")
    sp.add_argument("files", nargs="+")
    sp.set_defaults(func=cmd_add)

    sp = sub.add_parser("del", help="标记删除本地文件（还需 ci 提交）")
    sp.add_argument("files", nargs="+")
    sp.set_defaults(func=cmd_del)

    sp = sub.add_parser("rm", help="直接删远端文件/目录（不走工作副本）")
    add_target(sp)
    sp.add_argument("-m", "--message")
    sp.set_defaults(func=cmd_rm_remote)

    sp = sub.add_parser("mkdir", help="在远端建目录")
    add_target(sp)
    sp.add_argument("-m", "--message")
    sp.set_defaults(func=cmd_mkdir)

    sp = sub.add_parser("cat", help="直接看远端文件内容（不落盘）")
    add_target(sp)
    sp.set_defaults(func=cmd_cat)

    sp = sub.add_parser("info", help="看 URL/版本")
    add_target(sp, False)
    sp.add_argument("--local")
    sp.set_defaults(func=cmd_info)

    sp = sub.add_parser("proj", help="按项目名快速 checkout 项目目录")
    sp.add_argument("project", help="如 QDM559")
    sp.add_argument("--group", default="01_MOB")
    sp.add_argument("--sub", help="项目下的子路径，如 03_ProjectTest/02_SoftwareTestingReport")
    sp.add_argument("--local")
    sp.add_argument("--depth", choices=["empty", "files", "immediates", "infinity"])
    sp.add_argument("-r", "--rev")
    sp.set_defaults(func=cmd_checkout_project)

    sp = sub.add_parser("reg", help="看/清理 本地目录↔远端URL 登记表")
    sp.add_argument("--forget")
    sp.set_defaults(func=cmd_reg)

    sp = sub.add_parser("presets", help="看预设路径")
    sp.set_defaults(func=cmd_presets)
    return p


def main():
    p = build()
    a = p.parse_args()
    if not getattr(a, "cmd", None):
        p.print_help()
        sys.exit(0)
    if a.cmd not in ("presets", "reg") and os.environ.get("SVN_CHECK_CERT", "1") == "0":
        pass
    a.func(a)


if __name__ == "__main__":
    main()
