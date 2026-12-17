"""Mappings, IP addresses and the generated nginx config."""
import ipaddress, json, os, re, socket, subprocess

IFACE = os.environ.get("IPMAP_IFACE", "eth0")
STATE = os.environ.get("IPMAP_STATE", "/var/lib/ipmap/state.json")
CONF = os.environ.get("IPMAP_CONF", "/etc/nginx/ipmap.conf")


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"maps": [], "owned": []}


def write(path, text):
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def key(m):
    return f"{m['ip']}:{m['port']}/{m['proto']}"


def local_ips():
    links = json.loads(run("ip", "-j", "-4", "addr").stdout)
    return {a["local"] for i in links for a in i.get("addr_info", [])}


def address(action, ip):
    r = run("ip", "addr", action, f"{ip}/32", "dev", IFACE)
    if r.returncode and action == "add":
        raise ValueError(r.stderr.strip())


def render(maps):
    servers = "".join(
        f"  server {{ listen {m['ip']}:{m['port']}{' udp' if m['proto'] == 'udp' else ''}; "
        f"proxy_pass {m['target']}; }}\n" for m in maps)
    return "stream {\n" + servers + "}\n"


def apply(maps):
    """Write and reload. Restore the old config if nginx rejects the new one."""
    old = open(CONF).read() if os.path.exists(CONF) else ""
    write(CONF, render(maps))
    for cmd in (("nginx", "-t"), ("systemctl", "reload-or-restart", "nginx")):
        r = run(*cmd)
        if r.returncode:
            write(CONF, old)
            raise ValueError(r.stderr.strip())


def port_number(text):
    p = int(text)
    if not 0 < p < 65536:
        raise ValueError("Ports must be between 1 and 65535")
    return p


def add(name, ip, port, target, proto):
    state = load()
    ip = str(ipaddress.IPv4Address(ip.strip()))
    match = re.fullmatch(r"([A-Za-z0-9.-]+):(\d+)", target.strip())
    if not match:
        raise ValueError("Target must look like host:port")
    if proto not in ("tcp", "udp"):
        raise ValueError("Protocol must be tcp or udp")
    m = {"name": name.strip()[:40], "ip": ip, "port": port_number(port),
         "target": f"{match[1]}:{port_number(match[2])}", "proto": proto}
    if any(key(x) == key(m) for x in state["maps"]):
        raise ValueError("That IP and port are already mapped")
    new = ip not in local_ips()
    if new:
        if run("ping", "-c1", "-W1", ip).returncode == 0:
            raise ValueError(f"{ip} is already in use on your network")
        address("add", ip)
    try:
        apply(state["maps"] + [m])
    except ValueError:
        if new:
            address("del", ip)
        raise
    state["maps"].append(m)
    if new:
        state["owned"].append(ip)
    write(STATE, json.dumps(state, indent=2))


def remove(wanted):
    state = load()
    gone = next((m for m in state["maps"] if key(m) == wanted), None)
    if not gone:
        raise ValueError("That mapping no longer exists")
    state["maps"].remove(gone)
    apply(state["maps"])
    ip = gone["ip"]
    if ip in state["owned"] and not any(m["ip"] == ip for m in state["maps"]):
        address("del", ip)
        state["owned"].remove(ip)
    write(STATE, json.dumps(state, indent=2))


def status(m):
    if m["proto"] == "udp":
        return "unknown"
    host, port = m["target"].rsplit(":", 1)
    try:
        socket.create_connection((host, int(port)), timeout=0.4).close()
        return "up"
    except OSError:
        return "down"


def restore():
    """Re-add our IPs after a reboot, then bring nginx up."""
    state = load()
    for ip in state["owned"]:
        if ip not in local_ips():
            address("add", ip)
    apply(state["maps"])
