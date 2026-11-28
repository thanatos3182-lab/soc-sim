# SOC SIM v0.4 — NIGHT SHIFT

Terminal SOC learning game. Play BOTH sides of the same attack.
Python 3, stdlib only, no installs, no internet needed.

## Run it (proot Ubuntu / Termux)

```bash
mkdir -p ~/soc-sim
# put soc.py in ~/soc-sim/ (download it from the link Nyx sent)
cd ~/soc-sim
python3 soc.py
```

That's it. If `python3` isn't there: `apt update && apt install -y python3`

## Missions (6, ~60-90 min total)

RED TEAM — GHOST (play first)
- R1 Recon — whois, dig, nmap -sV
- R2 The Phish — OSINT, phishing simulator, creds capture
- R3 Get In — ssh, sudo -l, SUID privesc, plant a flag

BLUE TEAM — NIGHT SHIFT (same night, other side)
- B1 The Phish Lands — headers, dig/whois, curl -I, quarantine
- B2 Log Hunt — grep | awk | sort | uniq -c, ps, ss
- B3 Contain & Report — iptables, kill, passwd -l, incident report

## In-game help

- `help` — all commands the sim knows
- `hint` — full mini-lesson on your next step: WHAT to do, WHY it matters, and the exact command to TRY (costs 10 pts)
- `lesson <word>` — e.g. `lesson nmap` — lesson for a specific step
- `objectives` — what you still need to do
- `explain <command>` — e.g. `explain grep` — teaches the syntax
- `quit` — leave a mission

Every objective also prints a "Why it mattered" line when you complete it, so you learn as you play, not just at the end.

## v0.4 — Live Campaign (B14, unlock after B3)

- Red writes a real record — `campaign.json` — of what you actually did
  (recon, phish, login, privesc, miner PID, callback port), with a fresh
  attacker IP per campaign. `campaign` (Red only) shows it; `campaign new`
  starts a fresh one.
- Blue B1–B3 now read the logs built from YOUR campaign, not the canned
  ones. The old answers (185.220.101.47, PID 1337) are wrong here — find
  this campaign's IP, PID and port in the evidence. No campaign file yet?
  B1–B3 still use the canned Halcyon attack, so old saves keep working.
- B14 — The Incident Report: order the campaign timeline (`timeline`,
  then `timeline order <n...>`), name all five indicators (`indicators
  <ip> <domain> <user> <pid> <port>`), then write the report (`report`) —
  it saves to `incident-report.txt` and is graded. Wrong IP or a skipped
  step sends it back.
- 19 missions total now. B4 unlocks after B14.

## v0.2 — Week 2 (B4–B7, unlock after B3)

- B4 The Queue — 5 alerts, 2 real, 3 false positives. Triage CRITICAL first, `alerts` / `investigate` / `triage` / `escalate` / `close`.
- B5 Detection Rules — build an IOC rule and a behavioural rule, test both on a fresh log with a new IP. Watch the IOC rule miss.
- B6 MITRE ATT&CK — map the Halcyon attack: T1566.001, T1078, T1068, T1071, then `timeline`.
- B7 The Adaptive Attacker — capstone. One of 3 attacks picked at random each run (brute-force on Mike, web exploit with a webshell, reset phish on Priya). Old IOCs are wrong here — investigate fresh.
- New commands: `alerts`, `investigate`, `triage`, `escalate`, `close`, `rule new|test|list`, `mitre`, `map`, `timeline`.

## v0.1.2 fixes (from a review Fred ran)

- Objectives check real output, not just typed text — `nmap` needs `-sV`, the log-hunt needs the full pipeline, `grep` needs to actually find something.
- Quitting mid-mission saves your objectives — re-enter and it resumes where you left off.
- Bad commands (`head -n`, `find / -name`, etc.) give a friendly error instead of crashing.
- Missions unlock in story order (R1 → R2 → R3 → B1 → B2 → B3); finished ones replay.
- Quiz answers are graded exactly — `180` no longer passes for `80`.

Progress saves to `save.json` next to soc.py. Delete it to restart.
Ranks: Intern → Junior Analyst → Analyst → Senior Analyst → Threat Hunter → SOC Legend.

## Safety

All targets are fake in-game hosts (halcyon.shop, 185.220.101.47).
Nothing in this game touches a real network or a real machine.
