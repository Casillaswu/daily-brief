#!/usr/bin/env python3
"""Betroia data webhook client (stdlib only).

  betroia.py <A-E> <dataset> [key=value ...] [--all] [--csv FILE]
  betroia.py <A-E> --run <run_id>

POSTs the params, polls /runs/<run_id> until status=success/error, honours 429 Retry-After,
and with --all pages through limit/offset. Endpoint URLs: env BETROIA_HOOK_<A-E>, else ../endpoints.local.json, else ../SKILL.md.
"""
import argparse, csv, json, os, re, sys, time, urllib.error, urllib.request

# 接口方指定：前面的 Cloudflare 会拦默认的 Python-urllib UA（403 / 1010）
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
SKILL_MD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SKILL.md")


def endpoint(code):
    """地址查找顺序：环境变量 BETROIA_HOOK_<A-E> → 同目录上一级的 endpoints.local.json → SKILL.md 里的地址行。"""
    code = code.upper()
    env = os.environ.get(f"BETROIA_HOOK_{code}")
    if env:
        return env.rstrip("/")
    local = os.path.join(os.path.dirname(SKILL_MD), "endpoints.local.json")
    if os.path.exists(local):
        with open(local, encoding="utf-8") as f:
            url = (json.load(f) or {}).get(code)
        if url and url.startswith("https://"):
            return url.rstrip("/")
    with open(SKILL_MD, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"-\s*([A-E])\s.*?(https://\S+)", line)
            if m and m.group(1) == code:
                return m.group(2).rstrip("/")
    sys.exit(f"未找到接口 {code} 的地址：请设环境变量 BETROIA_HOOK_{code}，或在 endpoints.local.json 里填写")


def call(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    while True:
        req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
        req.add_header("User-Agent", USER_AGENT)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = int(e.headers.get("Retry-After") or 5)
                print(f"[429 限流，等待 {wait}s]", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 404:
                sys.exit("HTTP 404：地址错了或接口已停用")
            sys.exit(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        except urllib.error.URLError as e:
            sys.exit(f"网络错误：{e.reason}")


def wait_run(base, run_id, timeout):
    deadline = time.time() + timeout
    while True:
        res = call(f"{base}/runs/{run_id}")
        # two formats seen: {status, output, error} (observed) and {state, outcome, outputs, note} (documented)
        status = res.get("outcome") if res.get("state") == "done" else res.get("status")
        if status in ("success", "succeeded"):
            return (res.get("output") or res.get("outputs") or {}).get("data") or {}
        if status not in (None, "pending", "running", "queued"):
            why = res.get("error") or res.get("note") or json.dumps(res, ensure_ascii=False)[:1000]
            sys.exit(f"查询出错（run_id={run_id}，status={status}）：{why}")
        if time.time() > deadline:
            sys.exit(f"超时：run_id={run_id} 仍未完成，稍后用 --run {run_id} 再查")
        time.sleep(2.5)


def query(base, params, timeout):
    res = call(base, params)
    run_id = res.get("run_id")
    if run_id is None:
        sys.exit(f"未返回 run_id：{json.dumps(res, ensure_ascii=False)[:500]}")
    print(f"[run_id={run_id}]", file=sys.stderr)
    return wait_run(base, run_id, timeout)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("code", choices=list("ABCDEabcde"))
    p.add_argument("dataset", nargs="?")
    p.add_argument("params", nargs="*", metavar="key=value")
    p.add_argument("--run", help="只查已有 run_id")
    p.add_argument("--all", action="store_true", help="自动翻完所有页")
    p.add_argument("--csv", help="结果存成 CSV 文件")
    p.add_argument("--timeout", type=int, default=300)
    a = p.parse_args()
    base = endpoint(a.code)

    if a.run:
        data = wait_run(base, a.run, a.timeout)
    else:
        if not a.dataset:
            p.error("需要 dataset")
        params = {"dataset": a.dataset}
        for kv in a.params:
            if "=" not in kv:
                p.error(f"参数应为 key=value：{kv}")
            k, v = kv.split("=", 1)
            params[k] = v
        if "limit" not in params:  # limit is required by the API
            params["limit"] = "50" if a.dataset in ("admin_logs", "activity_config", "activity_config_history") else "200"
        data = query(base, params, a.timeout)
        if a.all:
            limit = int(params.get("limit") or 200)
            offset = int(params.get("offset") or 0)
            page = data
            while page.get("row_count") == limit:
                offset += limit
                page = query(base, {**params, "limit": str(limit), "offset": str(offset)}, a.timeout)
                data["rows"] = (data.get("rows") or []) + (page.get("rows") or [])
            data["row_count"] = len(data.get("rows") or [])

    rows, cols = data.get("rows") or [], data.get("columns") or []
    if rows and isinstance(rows[0], dict) and "error" in rows[0]:
        sys.exit(f"接口返回错误：{json.dumps(rows[0], ensure_ascii=False)}")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols)
            for r in rows:
                w.writerow([r.get(c) for c in cols] if isinstance(r, dict) else r)
        print(f"{len(rows)} 行 → {a.csv}（truncated={data.get('truncated')}）")
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
