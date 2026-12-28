#!/usr/bin/env python3
"""Put this PC's SSH public key back on the K1 Max after a firmware update.

Run on the PC, not the printer. ssh asks for the printer's root password.

    python restore_ssh_key.py [host] [--key FILE.pub]
"""
import argparse
import shlex
import subprocess
import sys
from pathlib import Path

# The K1's dropbear (2019.78) has no ed25519 support, and only does RSA with
# SHA-1, which current OpenSSH clients refuse. That leaves ECDSA.
DEFAULT_KEYS = ("id_ecdsa_k1.pub", "id_ecdsa.pub")

# Runs on the printer. dropbear only reads ~/.ssh/authorized_keys, and refuses
# keys if home, ~/.ssh or the file are group/world writable.
REMOTE = """\
set -e
KEY=@KEY@
H=$(awk -F: '$1=="root"{print $6}' /etc/passwd 2>/dev/null) || H=
H=${H:-/root}
F="$H/.ssh/authorized_keys"
mkdir -p "$H/.ssh"
touch "$F"
if grep -qxF "$KEY" "$F"; then
    echo "already present: ${KEY##* }"
else
    echo "$KEY" >> "$F"
    echo "added: ${KEY##* }"
fi
chmod go-w "$H"
chmod 700 "$H/.ssh"
chmod 600 "$F"
echo "done: $F"
"""


def find_key(path):
    ssh_dir = Path.home() / ".ssh"
    candidates = [Path(path)] if path else [ssh_dir / n for n in DEFAULT_KEYS]
    for p in candidates:
        if p.is_file():
            return p
    sys.exit("No ECDSA public key found: " + ", ".join(map(str, candidates))
             + f'\nMake one: ssh-keygen -t ecdsa -b 256 -f "{ssh_dir / "id_ecdsa_k1"}"')


def read_key(path):
    lines = path.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    # Also stops a private key being sent by mistake.
    if len(lines) != 1 or not lines[0].startswith("ecdsa-sha2-nistp"):
        sys.exit(f"{path} is not an ECDSA public key")
    return lines[0].strip()


def main():
    ap = argparse.ArgumentParser(description="Put this PC's SSH key back on the K1 Max.")
    ap.add_argument("host", nargs="?", default="k1-max")
    ap.add_argument("--key", help="public key file (default: ~/.ssh/id_ecdsa_k1.pub, then id_ecdsa.pub)")
    args = ap.parse_args()

    path = find_key(args.key)
    script = REMOTE.replace("@KEY@", shlex.quote(read_key(path)))
    print(f"Sending {path} to root@{args.host}", flush=True)
    # bytes, so Windows doesn't turn the line endings into CRLF
    rc = subprocess.run(["ssh", f"root@{args.host}", "sh -s"], input=script.encode()).returncode
    if rc == 0:
        print(f'Log in with: ssh -i "{path.with_suffix("")}" root@{args.host}')
    sys.exit(rc)


if __name__ == "__main__":
    main()
