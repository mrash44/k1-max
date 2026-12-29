# restore-ssh-key: specs

Puts your PC's SSH public key back on a rooted Creality K1 Max after a firmware
update wipes root's home folder (`/root`), so you can log in with the key again.

Run it on the PC, not the printer. It uses the key of whichever PC and user runs
it. No key is stored in the script.

> **AI disclosure:** the script and this README were written with the help of AI
> (Anthropic's Claude). Review before running.

**Status:** tested with dummy keys against a stand-in folder. Not yet run
against a real printer.

## Requirements

- Python 3 and the OpenSSH client (`ssh`) on the PC. No Python packages needed.
- A rooted printer with SSH on, and its root password.
- An ECDSA key pair on the PC. To make one:

  ```
  ssh-keygen -t ecdsa -b 256 -f ~/.ssh/id_ecdsa_k1
  ```

  In Windows `cmd`, use `%USERPROFILE%\.ssh\id_ecdsa_k1` as the path.

## Use

```
python restore_ssh_key.py [host] [--key FILE.pub]
```

| Option | Default | What it does |
|---|---|---|
| `host` | `k1-max` | Printer's hostname or IP address |
| `--key` | `~/.ssh/id_ecdsa_k1.pub`, then `~/.ssh/id_ecdsa.pub` | Public key file to send |

`ssh` asks for the root password. Afterwards the script prints the command for
logging in with the key.

## What it does

1. Finds the public key and checks that it is a single ECDSA public key. A
   private key or another key type is refused.
2. Connects once as `root` and sends a short shell script over SSH. No file is
   copied to the printer.
3. On the printer, adds the key to root's `~/.ssh/authorized_keys` if it isn't
   there already. Other keys are kept.
4. Removes group/world write from root's home, and sets `~/.ssh` to 700 and
   `authorized_keys` to 600.

On success it prints `added:` or `already present:` with the key's label, then
`done:` with the file path.

## Gotchas

- **ECDSA only.** The K1's SSH server is dropbear 2019.78. ed25519 keys and
  SHA-2 RSA signatures only arrived in
  [dropbear 2020.79](https://github.com/mkj/dropbear/blob/master/CHANGES), and
  current OpenSSH clients refuse the older SHA-1 RSA signatures by default.
- **Permissions matter.** dropbear ignores keys if root's home, `~/.ssh` or
  `authorized_keys` is group or world writable.
- **"Host key has changed" warning.** If the update regenerated the printer's
  host key, remove the old entry with `ssh-keygen -R k1-max` (or the IP address
  you use), then run the script again.
- **Each PC needs its own run.** Running it adds only that PC's key.
