#!/usr/bin/env python3
"""cmlab - load, save and grade shareable CML practice labs.

Lab layout (see README.md):
    labs/<name>/lab.yaml       CML-importable topology, initial configs, annotations, task sheet (lab notes)
    labs/<name>/grading.yaml   grading checks (answer key)
    labs/<name>/solution/*.cfg optional reference configs, one per node label

Connection settings come from environment variables or ./cmlab.local.yaml:
    CML_HOST, CML_USER (default admin), CML_PASS, CML_VERIFY_TLS (default false)
On macOS, if CML_PASS is unset the password is read from the keychain
(service CML_KEYCHAIN_SERVICE, default "cml"; account CML_USER).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    import requests
    import urllib3
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("cmlab needs 'requests' and 'pyyaml': pip install -r requirements.txt")

REPO = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- capacity model
# CML licenses cap the number of *running* nodes. Unmanaged switches and external
# connectors are free; every other node (routers, switches, servers, hosts) counts.
NO_LICENSE = {"unmanaged_switch", "external_connector"}
# CML 2.11+ meters two pools: network devices (routers, switches, firewalls, wireless) and
# auxiliary nodes (servers, hosts). Free = 5 network + 5 auxiliary; before 2.11 Free was 5 in total.
AUX_DEFS = {"server", "alpine", "ubuntu", "desktop", "chrome", "firefox", "net-tools", "nginx", "dnsmasq",
            "radius", "tacplus", "syslog", "splunk", "trex", "wan_emulator", "snort", "thousandeyes-ea"}
# (edition, network limit, auxiliary limit, total limit) - smallest first. Check Cisco for current limits.
EDITIONS = [("Free", None, None, 5),
            ("Free (2.11+)", 5, 5, None),
            ("Personal", None, None, 20),
            ("Personal Plus", None, None, 40)]
TIER_ABOVE = "Enterprise / Higher-Ed"
NODE_RAM_MB = {
    "iol-xe": 1024, "iol-xe-serial-4eth": 1024, "ioll2-xe": 1024, "iosv": 512, "iosvl2": 768,
    "csr1000v": 3072, "cat8000v": 4096, "iosxrv9000": 20480, "xrd": 3072, "frr": 256,
    "nxosv9000": 12288, "cat9000v-uadp": 18432, "cat9000v-q200": 12288, "asav": 2048,
    "ftdv": 8192, "alpine": 512, "server": 128, "desktop": 512, "ubuntu": 2048,
    "net-tools": 512, "dnsmasq": 512, "nginx": 256, "radius": 512, "tacplus": 512, "syslog": 512,
    "wan_emulator": 512, "unmanaged_switch": 0, "external_connector": 0,
}
RUNNING_STATES = {"BOOTED", "STARTED", "QUEUED"}


def tier_for(network: int, aux: int = 0) -> str:
    for name, net_cap, aux_cap, total_cap in EDITIONS:
        if total_cap is not None and network + aux > total_cap:
            continue
        if net_cap is not None and (network > net_cap or aux > aux_cap):
            continue
        return name
    return TIER_ABOVE


def topo_footprint(topo: dict) -> dict:
    """Resource footprint of a lab.yaml topology (works offline)."""
    nodes = topo.get("nodes", [])
    licensed = [n for n in nodes if n.get("node_definition") not in NO_LICENSE]
    ram = 0
    unknown = set()
    for n in nodes:
        d = n.get("node_definition")
        r = n.get("ram") or NODE_RAM_MB.get(d)
        if r is None:
            unknown.add(d)
        else:
            ram += r
    types: dict[str, int] = {}
    for n in licensed:
        types[n["node_definition"]] = types.get(n["node_definition"], 0) + 1
    aux = sum(1 for n in licensed if n["node_definition"] in AUX_DEFS)
    network = len(licensed) - aux
    return {"licensed": len(licensed), "network": network, "aux": aux, "total": len(nodes),
            "tier": tier_for(network, aux),
            "ram_gb": round(ram / 1024, 1), "types": types, "unknown_ram": sorted(unknown)}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
IOS_FAMILY = ("iol", "ios", "csr", "cat8", "cat9", "xr")


class CmlError(RuntimeError):
    pass


# --------------------------------------------------------------------------- config

def load_settings() -> dict:
    cfg: dict = {}
    for p in (Path.cwd() / "cmlab.local.yaml", REPO / "cmlab.local.yaml"):
        if p.exists():
            cfg = yaml.safe_load(p.read_text()) or {}
            break
    host = os.environ.get("CML_HOST") or cfg.get("host")
    if not host:
        raise CmlError("CML host not set: export CML_HOST=<ip-or-name> or create cmlab.local.yaml (see cmlab.local.yaml.example)")
    user = os.environ.get("CML_USER") or cfg.get("user") or "admin"
    password = os.environ.get("CML_PASS") or cfg.get("password")
    if not password and sys.platform == "darwin":
        service = os.environ.get("CML_KEYCHAIN_SERVICE") or cfg.get("keychain_service") or "cml"
        r = subprocess.run(["security", "find-generic-password", "-s", service, "-a", user, "-w"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            password = r.stdout.strip()
    if not password:
        raise CmlError("CML password not found: set CML_PASS (or the macOS keychain entry)")
    verify = str(os.environ.get("CML_VERIFY_TLS", cfg.get("verify_tls", False))).lower() in ("1", "true", "yes")
    if not verify:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    host = host if host.startswith("http") else f"https://{host}"
    node_limit = os.environ.get("CML_NODE_LIMIT") or cfg.get("node_limit")
    return {"base": host.rstrip("/"), "user": user, "password": password, "verify": verify,
            "node_limit": node_limit}


# --------------------------------------------------------------------------- REST API

class Cml:
    def __init__(self, s: dict):
        self.s = s
        self.http = requests.Session()
        self.http.verify = s["verify"]
        r = self.http.post(f"{s['base']}/api/v0/authenticate",
                           json={"username": s["user"], "password": s["password"]}, timeout=30)
        if r.status_code != 200:
            raise CmlError(f"CML login failed ({r.status_code}): {r.text[:200]}")
        self.http.headers["Authorization"] = f"Bearer {r.json()}"

    def req(self, method: str, path: str, **kw):
        r = self.http.request(method, f"{self.s['base']}/api/v0/{path}", timeout=kw.pop("timeout", 120), **kw)
        if r.status_code >= 400:
            raise CmlError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
        return r

    def labs(self) -> list[dict]:
        out = []
        for lab_id in self.req("GET", "labs", params={"show_all": "true"}).json():
            out.append(self.req("GET", f"labs/{lab_id}").json())
        return out

    def resolve(self, ref: str) -> dict:
        if UUID_RE.match(ref):
            return self.req("GET", f"labs/{ref}").json()
        hits = [l for l in self.labs() if l.get("lab_title") == ref]
        if not hits:
            raise CmlError(f"no lab titled {ref!r} (try: cmlab list)")
        if len(hits) > 1:
            raise CmlError(f"{len(hits)} labs titled {ref!r}; use the lab id instead")
        return hits[0]

    def import_yaml(self, text: str, title: str | None = None) -> dict:
        params = {"title": title} if title else {}
        return self.req("POST", "import", params=params, data=text.encode(),
                        headers={"Content-Type": "application/json"}).json()

    def download(self, lab_id: str) -> str:
        return self.req("GET", f"labs/{lab_id}/download").text

    def start(self, lab_id: str):
        self.req("PUT", f"labs/{lab_id}/start")

    def wait_converged(self, lab_id: str, timeout: int = 900):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.req("GET", f"labs/{lab_id}/check_if_converged").json():
                return
            time.sleep(5)
        raise CmlError(f"lab {lab_id} did not finish booting within {timeout}s")

    def extract_configs(self, lab_id: str):
        """Pull running configs into the lab, node by node (the lab-wide endpoint 404s on CML 2.10).
        Nodes that don't support extraction (e.g. plain servers) or aren't running are skipped."""
        skipped = []
        for n in self.nodes(lab_id):
            if n.get("node_definition") in NO_LICENSE or n.get("state") != "BOOTED":
                continue
            try:
                self.req("PUT", f"labs/{lab_id}/nodes/{n['id']}/extract_configuration", timeout=300)
            except CmlError:
                skipped.append(n["label"])
        if skipped:
            print(f"  note: could not extract configs from {', '.join(skipped)} (not supported by that node type)")

    def nodes(self, lab_id: str) -> list[dict]:
        return self.req("GET", f"labs/{lab_id}/nodes", params={"data": "true"}).json()

    def stop(self, lab_id: str):
        self.req("PUT", f"labs/{lab_id}/stop", timeout=600)

    def node_limit(self) -> int | None:
        """Licensed running-node capacity. Override with CML_NODE_LIMIT / node_limit in cmlab.local.yaml."""
        if self.s.get("node_limit"):
            return int(self.s["node_limit"])
        try:
            lic = self.req("GET", "licensing").json()
        except CmlError:
            return None
        total = 0
        for f in lic.get("features", []):
            if f.get("status") not in (None, "IN_COMPLIANCE"):
                continue
            m = re.search(r"(\d+)\s+nodes", f.get("description", ""))
            if m:
                total += int(m.group(1)) * max(1, int(f.get("in_use") or 1))
            elif "node" in f.get("name", "").lower():
                total += int(f.get("in_use") or 0)
        return total or None

    def usage(self) -> list[dict]:
        """Per-lab running licensed node counts."""
        out = []
        for lab in self.labs():
            ns = self.nodes(lab["id"]) if lab["state"] != "DEFINED_ON_CORE" else []
            running = [n for n in ns if n.get("state") in RUNNING_STATES and n.get("node_definition") not in NO_LICENSE]
            out.append({"lab": lab, "running": len(running)})
        return out


# --------------------------------------------------------------------------- MCP (device CLI)

class Mcp:
    """Minimal MCP streamable-HTTP client for the CML server's built-in /mcp endpoint.

    Used to run CLI commands on lab nodes (send_cli_command) without needing pyATS locally.
    """

    def __init__(self, s: dict):
        self.url = f"{s['base']}/mcp"
        self.http = requests.Session()
        self.http.verify = s["verify"]
        token = base64.b64encode(f"{s['user']}:{s['password']}".encode()).decode()
        self.http.headers.update({
            "X-Authorization": f"Basic {token}",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        })
        self.sid = None
        self.n = 0
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "cmlab", "version": "1"}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _post(self, payload: dict):
        headers = {"Mcp-Session-Id": self.sid} if self.sid else {}
        r = self.http.post(self.url, json=payload, headers=headers, timeout=600)
        if r.status_code >= 400:
            raise CmlError(f"MCP {payload.get('method')} -> {r.status_code}: {r.text[:300]}")
        self.sid = r.headers.get("Mcp-Session-Id", self.sid)
        return r

    def _rpc(self, method: str, params: dict):
        self.n += 1
        r = self._post({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        msgs = []
        if "text/event-stream" in r.headers.get("Content-Type", ""):
            data: list[str] = []
            for line in r.text.splitlines() + [""]:
                if line.startswith("data:"):
                    data.append(line[5:].lstrip())
                elif not line and data:
                    msgs.append(json.loads("\n".join(data)))
                    data = []
        else:
            msgs.append(r.json())
        for m in msgs:
            if m.get("id") == self.n:
                if "error" in m:
                    raise CmlError(f"MCP {method}: {m['error']}")
                return m["result"]
        raise CmlError(f"MCP {method}: no response")

    def tool(self, name: str, **args):
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise CmlError(text or f"{name} failed")
        sc = res.get("structuredContent")
        if isinstance(sc, dict) and "result" in sc:
            return sc["result"]
        try:
            j = json.loads(text)
            return j["result"] if isinstance(j, dict) and "result" in j else j
        except ValueError:
            return text

    def cli(self, lab_id: str, label: str, commands: str, config: bool = False) -> str:
        out = self.tool("send_cli_command", lab_id=lab_id, label=label, commands=commands, config_command=config)
        text = out if isinstance(out, str) else json.dumps(out, indent=1)
        return text.replace("\r\n", "\n").replace("\r", "\n")


# --------------------------------------------------------------------------- YAML + config cleaning

class _Dumper(yaml.SafeDumper):
    pass


def _str_rep(dumper, data):
    if "\n" in data:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)


_Dumper.add_representer(str, _str_rep)


def dump_yaml(obj) -> str:
    return yaml.dump(obj, Dumper=_Dumper, sort_keys=False, width=1000, allow_unicode=True)


VOLATILE = ("Building configuration", "Current configuration :", "! Last configuration change",
            "! NVRAM config last updated", "! No configuration change since")


def clean_ios_config(text: str) -> str:
    """Strip volatile/noisy lines (timestamps, self-signed PKI blobs) so configs diff cleanly in git."""
    out: list[str] = []
    skip = None
    for raw in text.replace("\r", "").split("\n"):
        line = raw.rstrip()
        if skip == "cert":
            if line.strip() == "quit":
                skip = None
            continue
        if skip == "tp":
            if line.startswith(" "):
                continue
            skip = None
        if line.startswith(VOLATILE):
            continue
        if line.startswith("crypto pki trustpoint TP-self-signed"):
            skip = "tp"
            continue
        if line.startswith("crypto pki certificate chain TP-self-signed"):
            skip = "cert"
            continue
        if line == "!" and out and out[-1] == "!":
            continue
        out.append(line)
    while out and out[0] in ("", "!"):
        out.pop(0)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


def clean_topology(text: str) -> dict:
    topo = yaml.safe_load(text)
    for node in topo.get("nodes", []):
        if not str(node.get("node_definition", "")).startswith(IOS_FAMILY):
            continue
        cfg = node.get("configuration")
        if isinstance(cfg, str):
            node["configuration"] = clean_ios_config(cfg)
        elif isinstance(cfg, list):
            for f in cfg:
                if isinstance(f, dict) and isinstance(f.get("content"), str):
                    f["content"] = clean_ios_config(f["content"])
    return topo


def node_config_text(node: dict) -> str:
    cfg = node.get("configuration")
    if isinstance(cfg, list):
        return cfg[0].get("content", "") if cfg else ""
    return cfg or ""


def set_node_config_text(node: dict, text: str):
    cfg = node.get("configuration")
    if isinstance(cfg, list) and cfg:
        cfg[0]["content"] = text
    else:
        node["configuration"] = [{"name": "ios_config.txt", "content": text}]


BORDER_STYLES = {"solid": "", "dotted": "2,2", "dashed": "4,2"}


def normalize_for_import(topo: dict) -> dict:
    """Accept files exported via the CML MCP server (friendly border styles) as well as REST exports."""
    for a in topo.get("annotations", []) or []:
        if a.get("border_style") in BORDER_STYLES:
            a["border_style"] = BORDER_STYLES[a["border_style"]]
    return topo


def merge_solution(initial: str, solution: str) -> str:
    lines = initial.rstrip().split("\n")
    if lines and lines[-1].strip() == "end":
        lines.pop()
    return "\n".join(lines) + "\n!\n" + solution.strip() + "\n!\nend\n"


# --------------------------------------------------------------------------- grading

def flat_expects(expects: list) -> list[dict]:
    """YAML anchors can't be spliced into a list, so `[{...}, *anchor]` nests a list: flatten it."""
    out = []
    for e in expects or []:
        out.extend(flat_expects(e) if isinstance(e, list) else [e])
    return out


def evaluate(output: str, expects: list) -> list[str]:
    """Return a list of failure messages (empty == pass)."""
    fails = []
    for e in flat_expects(expects):
        (op, arg), = e.items()
        if op == "contains":
            if arg not in output:
                fails.append(f"expected to contain {arg!r}")
        elif op == "not_contains":
            if arg in output:
                fails.append(f"must not contain {arg!r}")
        elif op == "regex":
            if not re.search(arg, output, re.M):
                fails.append(f"expected to match /{arg}/")
        elif op == "not_regex":
            if re.search(arg, output, re.M):
                fails.append(f"must not match /{arg}/")
        elif op == "count":
            n = len(re.findall(arg["regex"], output, re.M))
            if "equals" in arg and n != arg["equals"]:
                fails.append(f"expected {arg['equals']} matches of /{arg['regex']}/, found {n}")
            if "min" in arg and n < arg["min"]:
                fails.append(f"expected at least {arg['min']} matches of /{arg['regex']}/, found {n}")
            if "max" in arg and n > arg["max"]:
                fails.append(f"expected at most {arg['max']} matches of /{arg['regex']}/, found {n}")
        else:
            fails.append(f"unknown expectation {op!r} in grading.yaml")
    return fails


# A console syslog line such as "*Dec 29 2026 14:12:51.813: %SYS-5-CONFIG_I: ..." or "%LINK-3-UPDOWN: ..."
_SYSLOG_LINE = re.compile(r"^\s*(\*?\w{3}\s+\d+\s.*?:\s*)?%[A-Z0-9_]+-\d-[A-Z0-9_]+:")


def log_only(out: str) -> bool:
    """True when a capture holds nothing but blank or syslog lines (the device printed a log instead of the output)."""
    return all(not ln.strip() or _SYSLOG_LINE.match(ln) for ln in out.splitlines())


def grade(lab_dir: Path, lab_ref: str, out_root: Path | None, tasks_filter: set[str] | None) -> Path:
    g = yaml.safe_load((lab_dir / "grading.yaml").read_text())
    s = load_settings()
    cml = Cml(s)
    lab = cml.resolve(lab_ref)
    lab_id = lab["id"]
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = (out_root or lab_dir / "attempts") / stamp
    (out / "configs").mkdir(parents=True, exist_ok=True)

    selected = [t for t in g["tasks"] if not tasks_filter or str(t["id"]) in tasks_filter]
    per_dev: dict[str, list[str]] = {}
    for t in selected:
        for c in t.get("checks", []):
            per_dev.setdefault(c["device"], [])
            if c["command"] not in per_dev[c["device"]]:
                per_dev[c["device"]].append(c["command"])
    for dev in g.get("devices", []):
        per_dev.setdefault(dev, []).append("show running-config")

    states = {n["label"]: n.get("state") for n in cml.nodes(lab_id)}
    down = [d for d in per_dev if states.get(d) != "BOOTED"]
    if down:
        print(f"  WARNING: not running: {', '.join(f'{d} ({states.get(d, 'missing')})' for d in down)}"
              " - checks on these devices will fail. (Node license limit reached? Stop other labs.)")

    def collect(dev: str) -> dict[tuple[str, str], str]:
        if dev in down:
            return {(dev, c): f"<<ERROR node {dev} is not running (state {states.get(dev, 'missing')})>>" for c in per_dev[dev]}
        res = {}
        try:
            client = Mcp(s)
        except CmlError as e:
            return {(dev, c): f"<<ERROR connecting: {e}>>" for c in per_dev[dev]}
        for cmd in per_dev[dev]:
            try:
                o = client.cli(lab_id, dev, cmd)
                # A syslog message can land in the capture instead of the command's output. Retry a couple of times.
                for _ in range(2):
                    if not log_only(o):
                        break
                    time.sleep(3)
                    o = client.cli(lab_id, dev, cmd)
                res[(dev, cmd)] = o
            except CmlError as e:
                res[(dev, cmd)] = f"<<ERROR running command: {e}>>"
        return res

    # Optional `traffic:` list: commands run one at a time, in order, before any check is collected
    # (e.g. pings with a DSCP value, so QoS class counters have something to show).
    traffic_log = []
    pre = g.get("traffic", [])
    if pre:
        print(f"  generating test traffic ({len(pre)} commands) ", end="", flush=True)
        try:
            tclient = Mcp(s)
        except CmlError as e:
            tclient = None
            traffic_log.append({"device": "-", "command": "-", "output": f"<<ERROR connecting: {e}>>"})
        for t in pre:
            if tclient is None or t["device"] in down:
                o = f"<<ERROR node {t['device']} is not running>>" if tclient else "<<ERROR no MCP connection>>"
            else:
                try:
                    o = tclient.cli(lab_id, t["device"], t["command"])
                except CmlError as e:
                    o = f"<<ERROR running command: {e}>>"
            traffic_log.append({"device": t["device"], "command": t["command"], "output": o})
            print(".", end="", flush=True)
        print()

    print(f"  running {sum(map(len, per_dev.values()))} commands on {len(per_dev)} devices ", end="", flush=True)
    cache: dict[tuple[str, str], str] = {}
    with ThreadPoolExecutor(max_workers=min(8, len(per_dev) or 1)) as pool:
        for fut in as_completed([pool.submit(collect, d) for d in per_dev]):
            cache.update(fut.result())
            print(".", end="", flush=True)
    print()

    def run(dev: str, cmd: str) -> str:
        return cache[(dev, cmd)]

    results, total, earned = [], 0, 0
    for task in selected:
        tid = str(task["id"])
        print(f"  task {tid:>4}: {task['title']:<38}", end="", flush=True)
        checks = []
        for c in task.get("checks", []):
            o = run(c["device"], c["command"])
            fails = evaluate(o, c.get("expect", []))
            checks.append({"device": c["device"], "command": c["command"], "description": c.get("description", ""),
                           "passed": not fails, "failures": fails, "output": o})
        ok = all(c["passed"] for c in checks)
        pts = task.get("points", 0)
        total += pts
        earned += pts if ok else 0
        print(f"{'PASS' if ok else 'FAIL'}  {pts if ok else 0}/{pts}")
        results.append({"id": tid, "title": task["title"], "points": pts, "earned": pts if ok else 0,
                        "passed": ok, "checks": checks})

    for dev in g.get("devices", []):
        o = run(dev, "show running-config")
        (out / "configs" / f"{dev}.cfg").write_text(clean_ios_config(o) if not o.startswith("<<ERROR") else o)

    summary = {"lab": g.get("title", lab_dir.name), "lab_dir": str(lab_dir), "cml_lab_id": lab_id,
               "cml_lab_title": lab.get("lab_title"), "graded_at": stamp, "score": earned, "max_score": total,
               "pass_mark": g.get("pass_mark"), "tasks": results, "traffic": traffic_log}
    (out / "results.json").write_text(json.dumps(summary, indent=2))
    (out / "report.md").write_text(render_report(summary))
    return out


def render_report(r: dict) -> str:
    pct = 100 * r["score"] / r["max_score"] if r["max_score"] else 0
    lines = [f"# Grading report: {r['lab']}", "",
             f"- CML lab: {r['cml_lab_title']} (`{r['cml_lab_id']}`)",
             f"- Graded: {r['graded_at']}",
             f"- **Score: {r['score']}/{r['max_score']} ({pct:.0f}%)**"
             + (f", pass mark {r['pass_mark']}%: **{'PASS' if pct >= r['pass_mark'] else 'FAIL'}**" if r.get("pass_mark") else ""),
             "", "Tasks are scored all-or-nothing, as in the CCIE lab.", "",
             "| Task | Title | Points | Result |", "|---|---|---|---|"]
    for t in r["tasks"]:
        lines.append(f"| {t['id']} | {t['title']} | {t['earned']}/{t['points']} | {'PASS' if t['passed'] else 'FAIL'} |")
    lines.append("")
    for t in r["tasks"]:
        if t["passed"]:
            continue
        lines += [f"## Task {t['id']}: {t['title']}", ""]
        for c in t["checks"]:
            if c["passed"]:
                continue
            lines.append(f"- **{c['device']}** `{c['command']}`: {c['description']}")
            for f in c["failures"]:
                lines.append(f"  - {f}")
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- commands

def cmd_list(a):
    cml = Cml(load_settings())
    for l in cml.labs():
        print(f"{l['id']}  {l['state']:<10} {l.get('node_count', '?'):>3} nodes  {l['lab_title']}")


def cmd_load(a):
    lab_dir = Path(a.lab_dir)
    topo = yaml.safe_load((lab_dir / "lab.yaml").read_text())
    title = a.title or topo["lab"]["title"]
    if a.with_solution:
        sol = lab_dir / "solution"
        for node in topo["nodes"]:
            f = sol / f"{node['label']}.cfg"
            if f.exists():
                set_node_config_text(node, merge_solution(node_config_text(node), f.read_text()))
        title = a.title or f"{title} [solution]"
    cml = Cml(load_settings())
    fp = topo_footprint(topo)
    print(f"footprint: {fp['network']} network + {fp['aux']} host nodes ({fp['tier']} edition or higher), "
          f"~{fp['ram_gb']} GB RAM allocated")
    if a.start:
        ensure_capacity(cml, fp["licensed"], a.make_room, Path(a.save_dir))
    res = cml.import_yaml(dump_yaml(normalize_for_import(topo)), title=title)
    lab_id = res["id"]
    for w in res.get("warnings", []) or []:
        print(f"warning: {w}")
    print(f"imported '{title}' as {lab_id}")
    if a.start:
        cml.start(lab_id)
        print("starting...", flush=True)
        if a.wait:
            cml.wait_converged(lab_id)
            down = [n["label"] for n in cml.nodes(lab_id) if n.get("state") != "BOOTED"
                    and n.get("node_definition") not in ("unmanaged_switch", "external_connector")]
            if down:
                print(f"WARNING: these nodes did not start: {', '.join(down)}. "
                      "Your CML license node limit may be reached: stop other labs and start them again.")
            else:
                print("all nodes booted")
    return lab_id


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "lab"


def save_lab(cml: Cml, lab: dict, out: Path, extract: bool):
    if extract and lab["state"] == "STARTED":
        cml.extract_configs(lab["id"])
    topo = clean_topology(cml.download(lab["id"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump_yaml(topo))
    return out


def save_and_stop(cml: Cml, lab: dict, save_dir: Path | None):
    if save_dir is not None:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
        out = save_lab(cml, lab, save_dir / f"{slug(lab['lab_title'])}-{stamp}.yaml", extract=True)
        print(f"  saved '{lab['lab_title']}' -> {out}")
    if lab["state"] == "STARTED":
        cml.stop(lab["id"])
        print(f"  stopped '{lab['lab_title']}'")


def ensure_capacity(cml: Cml, need: int, make_room: bool, save_dir: Path | None, exclude: str | None = None):
    """Make sure `need` licensed nodes can start; optionally save+stop other labs to free them."""
    limit = cml.node_limit()
    if not limit:
        print("note: could not read the license node limit; skipping capacity check")
        return
    usage = [u for u in cml.usage() if u["lab"]["id"] != exclude]
    used = sum(u["running"] for u in usage)
    free = limit - used
    if need <= free:
        print(f"capacity: need {need} nodes, {free}/{limit} free")
        return
    running = sorted((u for u in usage if u["running"]), key=lambda u: -u["running"])
    if need > limit:
        raise CmlError(f"lab needs {need} licensed nodes but this server is licensed for {limit}; "
                       f"it needs a larger CML edition")
    if not make_room:
        names = ", ".join(f"'{u['lab']['lab_title']}' ({u['running']})" for u in running)
        raise CmlError(f"lab needs {need} licensed nodes, only {free}/{limit} free. Running: {names}. "
                       "Stop some (cmlab stop <lab>) or re-run with --make-room to save and stop them automatically")
    for u in running:
        if free >= need:
            break
        print(f"making room: saving and stopping '{u['lab']['lab_title']}' ({u['running']} nodes)")
        save_and_stop(cml, u["lab"], save_dir)
        free += u["running"]


def cmd_status(a):
    cml = Cml(load_settings())
    limit = cml.node_limit()
    usage = cml.usage()
    used = sum(u["running"] for u in usage)
    print(f"license: {used}/{limit or '?'} licensed nodes running" + (f", {limit - used} free" if limit else ""))
    try:
        st = cml.req("GET", "system_stats").json().get("all", {})
        mem = st.get("memory", {})
        print(f"host:    {st['cpu']['count']} CPUs ({st['cpu']['percent']}% busy), "
              f"RAM {mem['free'] / 2**30:.1f}/{mem['total'] / 2**30:.1f} GB free")
    except (CmlError, KeyError):
        pass
    for u in usage:
        l = u["lab"]
        print(f"  {l['state']:<16} {u['running']:>2} running  {l['lab_title']}")


def cmd_stop(a):
    cml = Cml(load_settings())
    if a.all:
        labs = [l for l in cml.labs() if a.include_stopped or l["state"] == "STARTED"]
    else:
        labs = [cml.resolve(r) for r in a.labs]
    if not labs:
        print("nothing to stop")
    save_dir = None if a.no_save else Path(a.save_dir)
    for lab in labs:
        print(f"'{lab['lab_title']}' ({lab['state']})")
        save_and_stop(cml, lab, save_dir)


CATALOG_START, CATALOG_END = "<!-- catalog:start -->", "<!-- catalog:end -->"


TASKS_HEADER = ("<!-- Generated by `cmlab catalog` from the Lab Notes in lab.yaml. "
                "Edit the notes there, then rerun `cmlab catalog`. -->\n\n")


def render_tasks(d: Path) -> str:
    """tasks.md: the lab's task sheet (lab.notes), so it can be read without opening lab.yaml or CML."""
    topo = yaml.safe_load((d / "lab.yaml").read_text())
    return TASKS_HEADER + (topo.get("lab", {}).get("notes") or "").strip() + "\n"


def lab_dirs(root: Path) -> list[Path]:
    return sorted(p for p in (root / "labs").iterdir() if (p / "lab.yaml").exists())


def catalog_table(root: Path) -> str:
    rows = ["| Lab | Level | Track | Topics | Time | Points | Network nodes | Host nodes | Min. CML edition | RAM (alloc.) |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    rank = {"CCNA": 0, "CCNP": 1, "CCIE": 2}

    def meta_of(d: Path) -> dict:
        return yaml.safe_load((d / "meta.yaml").read_text()) or {} if (d / "meta.yaml").exists() else {}

    dirs = [p for p in (root / "labs").iterdir() if (p / "lab.yaml").exists()]
    for d in sorted(dirs, key=lambda d: (rank.get(str(meta_of(d).get("level", "")).split()[0] if meta_of(d).get("level") else "", 9), d.name)):
        topo = yaml.safe_load((d / "lab.yaml").read_text())
        meta = meta_of(d)
        g = yaml.safe_load((d / "grading.yaml").read_text()) if (d / "grading.yaml").exists() else {}
        fp = topo_footprint(topo)
        pts = sum(t.get("points", 0) for t in g.get("tasks", []))
        rows.append(f"| [{d.name}](labs/{d.name}) ([tasks](labs/{d.name}/tasks.md)) | {meta.get('level', '?')} | {meta.get('track', '?')} "
                    f"| {', '.join(meta.get('topics', []))} | {meta.get('time', '?')} | {pts} | {fp['network']} "
                    f"| {fp['aux']} | {fp['tier']} | {fp['ram_gb']} GB |")
    return "\n".join(rows)


def render_readme(root: Path) -> tuple[str, str]:
    readme = (root / "README.md").read_text()
    i, j = readme.find(CATALOG_START), readme.find(CATALOG_END)
    if i < 0 or j < 0:
        raise CmlError("README.md has no catalog markers")
    new = readme[: i + len(CATALOG_START)] + "\n" + catalog_table(root) + "\n" + readme[j:]
    return readme, new


def cmd_catalog(a):
    for d in lab_dirs(REPO):
        t = render_tasks(d)
        f = d / "tasks.md"
        if not f.exists() or f.read_text() != t:
            f.write_text(t)
            print(f"{f.relative_to(REPO)} updated")
    old, new = render_readme(REPO)
    if old != new:
        (REPO / "README.md").write_text(new)
        print("README.md lab catalog updated")
    else:
        print("README.md lab catalog is up to date")


def cmd_save(a):
    cml = Cml(load_settings())
    lab = cml.resolve(a.lab)
    if a.extract:
        print("extracting running configs from nodes...", flush=True)
        cml.extract_configs(lab["id"])
    topo = clean_topology(cml.download(lab["id"]))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump_yaml(topo))
    print(f"saved '{lab['lab_title']}' -> {out}")


def cmd_grade(a):
    lab_dir = Path(a.lab_dir)
    print(f"grading {lab_dir.name} against CML lab '{a.lab}'")
    out = grade(lab_dir, a.lab, Path(a.out) if a.out else None, set(a.task) if a.task else None)
    r = json.loads((out / "results.json").read_text())
    print(f"\nscore {r['score']}/{r['max_score']}  -> {out}/report.md")


def cmd_delete(a):
    cml = Cml(load_settings())
    lab = cml.resolve(a.lab)
    if not a.yes:
        if input(f"Delete lab '{lab['lab_title']}' ({lab['id']}) and all its state? [y/N] ").lower() != "y":
            return
    if lab["state"] != "DEFINED_ON_CORE":
        cml.req("PUT", f"labs/{lab['id']}/stop")
        cml.req("PUT", f"labs/{lab['id']}/wipe")
    cml.req("DELETE", f"labs/{lab['id']}")
    print(f"deleted '{lab['lab_title']}'")


def cmd_mcp(a):
    """stdio MCP proxy to the CML server's built-in /mcp endpoint, for Claude Code (.mcp.json).

    Credentials come from the same place as every other command (env, cmlab.local.yaml,
    keychain). The auth header is passed to mcp-remote through an environment variable,
    so the password never appears on a command line.
    """
    import shutil
    st = load_settings()
    npx = shutil.which("npx") or next((p for p in ("/opt/homebrew/bin/npx", "/usr/local/bin/npx")
                                       if os.path.exists(p)), None)
    if not npx:
        raise CmlError("npx not found: install Node.js 18+ (needed for mcp-remote)")
    env = dict(os.environ)
    token = base64.b64encode(f"{st['user']}:{st['password']}".encode()).decode()
    env["CML_MCP_AUTH"] = f"Basic {token}"
    if not st["verify"]:
        env["NODE_TLS_REJECT_UNAUTHORIZED"] = "0"
    os.execve(npx, [npx, "-y", "mcp-remote", f"{st['base']}/mcp",
                    "--header", "X-Authorization:${CML_MCP_AUTH}"], env)


def cmd_check(a):
    """Static validation of a lab folder (no CML needed) - suitable for CI."""
    ok = True
    for d in a.lab_dirs:
        d = Path(d)
        topo = yaml.safe_load((d / "lab.yaml").read_text())
        labels = {n["label"] for n in topo.get("nodes", [])}
        title = (topo.get("lab") or {}).get("title", "")
        if len(title) > 64:
            problems.append(f"lab title is {len(title)} characters; CML import allows at most 64")
        problems = []
        gp = d / "grading.yaml"
        if gp.exists():
            g = yaml.safe_load(gp.read_text())
            ids = [str(t["id"]) for t in g.get("tasks", [])]
            if len(ids) != len(set(ids)):
                problems.append("duplicate task ids in grading.yaml")
            for dev in g.get("devices", []):
                if dev not in labels:
                    problems.append(f"grading devices: {dev} not in topology")
            if not (d / "guide.md").exists():
                problems.append("missing guide.md (command selection guide for the lab)")
            for t in g.get("traffic", []):
                if t.get("device") not in labels or not t.get("command"):
                    problems.append(f"traffic: {t} needs a topology device and a command")
            for t in g.get("tasks", []):
                for c in t.get("checks", []):
                    if c["device"] not in labels:
                        problems.append(f"task {t['id']}: device {c['device']} not in topology")
                    for e in flat_expects(c.get("expect", [])):
                        (op, arg), = e.items()
                        if op in ("regex", "not_regex"):
                            try:
                                re.compile(arg)
                            except re.error as ex:
                                problems.append(f"task {t['id']}: bad regex {arg!r}: {ex}")
        else:
            problems.append("no grading.yaml")
        sol = d / "solution"
        if sol.exists():
            for f in sol.glob("*.cfg"):
                if f.stem not in labels:
                    problems.append(f"solution/{f.name}: no node labelled {f.stem}")
        if not (topo.get("lab", {}).get("notes") or "").strip():
            problems.append("lab.notes (task sheet) is empty")
        elif not (d / "tasks.md").exists() or (d / "tasks.md").read_text() != render_tasks(d):
            problems.append("tasks.md is missing or out of date: run `cmlab catalog`")
        if not (d / "meta.yaml").exists():
            problems.append("no meta.yaml (level, track, time, topics)")
        else:
            meta = yaml.safe_load((d / "meta.yaml").read_text()) or {}
            for k in ("level", "track", "time", "topics"):
                if not meta.get(k):
                    problems.append(f"meta.yaml: missing {k}")
        fp = topo_footprint(topo)
        if fp["unknown_ram"]:
            problems.append(f"unknown RAM for node types {fp['unknown_ram']}: add them to NODE_RAM_MB")
        print(f"{'OK ' if not problems else 'BAD'} {d}")
        for p in problems:
            print(f"    - {p}")
        ok &= not problems
    try:
        old, new = render_readme(REPO)
        if old != new:
            print("BAD README.md lab catalog is stale: run `cmlab catalog`")
            ok = False
    except CmlError as e:
        print(f"BAD {e}")
        ok = False
    sys.exit(0 if ok else 1)


def main(argv=None):
    p = argparse.ArgumentParser(prog="cmlab", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list labs on the CML server").set_defaults(fn=cmd_list)

    s = sub.add_parser("load", help="import a lab folder into CML")
    s.add_argument("lab_dir")
    s.add_argument("--title", help="override the lab title in CML")
    s.add_argument("--start", action="store_true", help="start the lab after import")
    s.add_argument("--wait", action="store_true", help="with --start: wait until all nodes have booted")
    s.add_argument("--with-solution", action="store_true", help="merge solution/*.cfg into startup configs (authors: verify grading)")
    s.add_argument("--make-room", action="store_true", help="with --start: save and stop other running labs if the license node limit would be exceeded")
    s.add_argument("--save-dir", default="saves", help="where --make-room saves labs it stops (default: saves/, gitignored)")
    s.set_defaults(fn=cmd_load)

    sub.add_parser("status", help="license node usage, host capacity and running labs").set_defaults(fn=cmd_status)

    s = sub.add_parser("stop", help="save (extract configs + export YAML) and stop labs")
    s.add_argument("labs", nargs="*", help="lab ids or exact titles")
    s.add_argument("--all", action="store_true", help="every running lab")
    s.add_argument("--include-stopped", action="store_true", help="with --all: also export labs that are already stopped")
    s.add_argument("--save-dir", default="saves", help="export folder (default: saves/, gitignored)")
    s.add_argument("--no-save", action="store_true", help="stop without exporting")
    s.set_defaults(fn=cmd_stop)

    sub.add_parser("catalog", help="regenerate the README lab table and each lab's tasks.md").set_defaults(fn=cmd_catalog)

    s = sub.add_parser("save", help="export a CML lab to a clean YAML file")
    s.add_argument("lab", help="lab id or exact title")
    s.add_argument("--out", required=True, help="output file, e.g. labs/<name>/lab.yaml or my-progress.yaml")
    s.add_argument("--extract", action="store_true", help="pull current running configs into the export first (save your progress)")
    s.set_defaults(fn=cmd_save)

    s = sub.add_parser("grade", help="grade a running lab against <lab_dir>/grading.yaml")
    s.add_argument("lab_dir")
    s.add_argument("--lab", required=True, help="CML lab id or exact title to grade")
    s.add_argument("--task", action="append", help="grade only this task id (repeatable)")
    s.add_argument("--out", help="attempts folder (default <lab_dir>/attempts)")
    s.set_defaults(fn=cmd_grade)

    s = sub.add_parser("delete", help="stop, wipe and delete a lab from CML")
    s.add_argument("lab", help="lab id or exact title")
    s.add_argument("--yes", action="store_true", help="don't ask for confirmation")
    s.set_defaults(fn=cmd_delete)

    s = sub.add_parser("check", help="validate lab folders without touching CML (CI)")
    s.add_argument("lab_dirs", nargs="+")
    s.set_defaults(fn=cmd_check)

    sub.add_parser("mcp", help="run the CML MCP proxy for Claude Code (used by .mcp.json)").set_defaults(fn=cmd_mcp)

    a = p.parse_args(argv)
    try:
        a.fn(a)
    except CmlError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
