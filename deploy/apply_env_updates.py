"""Merge KEY=VALUE updates into a systemd EnvironmentFile (.env) in place.

Usage: MANAGED_KEYS="A B C" python3 apply_env_updates.py <updates-file> <env-file>
Prints the names whose values changed. Never prints values.
"""
import os, re, sys
managed = set(os.environ["MANAGED_KEYS"].split())
updates_path, env_path = sys.argv[1], sys.argv[2]
updates = {}
for raw in open(updates_path, encoding="utf-8").read().splitlines():
    if not raw.strip():
        continue
    name, sep, value = raw.partition("=")
    if not sep or name not in managed:
        sys.exit(f"rejected key name: {name!r}")
    if not value or re.search(r"[\s'\"#\\$`]", value):
        sys.exit(f"rejected value for {name}: empty or contains whitespace/quote/#/$/backslash")
    updates[name] = value
lines = open(env_path, encoding="utf-8").read().splitlines()
changed, seen = [], set()
for i, line in enumerate(lines):
    name = line.split("=", 1)[0].strip()
    if name in updates and not line.lstrip().startswith("#"):
        seen.add(name)
        new = f"{name}={updates[name]}"
        if line != new:
            lines[i] = new
            changed.append(name)
for name, value in updates.items():
    if name not in seen:
        lines.append(f"{name}={value}")
        changed.append(name)
tmp = env_path + ".tmp"
with open(tmp, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, env_path)
print(" ".join(changed))
