# Put your SSH key back on the K1 Max

A firmware update wipes your SSH key from the printer. This puts it back, so you
can log in without typing the password. Run it on your PC, not the printer.

> **AI disclosure:** the script and this README were written with the help of AI
> (Anthropic's Claude). Review before running.

**Status:** tested with dummy keys only. Not yet run against a real printer.

## Put the key back

You need Python 3 on the PC, and SSH turned on at the printer.

1. Open a terminal in this folder.
2. Run:

   ```
   python restore_ssh_key.py
   ```

3. Type the printer's root password when asked.
4. Look for `added:` or `already present:`, then `done:`.
5. Run the `ssh -i ...` command it prints. You should get in without the root
   password.

Each PC has its own key, so do this on every PC you use.

## Make a key (only if the PC doesn't have one)

1. In PowerShell:

   ```powershell
   ssh-keygen -t ecdsa -b 256 -f "$HOME\.ssh\id_ecdsa_k1"
   ```

   On Linux or Mac:

   ```sh
   ssh-keygen -t ecdsa -b 256 -f ~/.ssh/id_ecdsa_k1
   ```

2. Follow the steps above to put it on the printer.

## Use a different printer address

The script looks for a printer called `k1-max`. To use an IP address instead,
swap in your printer's:

```
python restore_ssh_key.py 192.168.1.50
```

## Use a different key

Give it the `.pub` file. It has to be an ECDSA key:

```
python restore_ssh_key.py --key path/to/key.pub
```

## If it breaks

| Problem | What to do |
|---|---|
| "Host key has changed" / "REMOTE HOST IDENTIFICATION HAS CHANGED" | Normal after a firmware update. Run `ssh-keygen -R k1-max` (or the IP address you use), then run the script again. |
| "Could not resolve hostname" | Use the printer's IP address, as above. |
| "Connection refused" or "timed out" | Check the printer is on, on the same network, and has SSH turned on. The update may have turned it off or removed root. |
| "Permission denied" | Wrong root password. The update may have reset it. |
| "No ECDSA public key found" | [Make a key](#make-a-key-only-if-the-pc-doesnt-have-one). |
| "is not an ECDSA public key" | Wrong file or key type. Use the `.pub` file, and make an ECDSA key if yours is another type. |
| Still asks for the root password afterwards | Log in with the exact `ssh -i ...` command the script printed. If it still asks, run the script again. |

---

How it works and why it's ECDSA only: [SPECS.md](SPECS.md)
