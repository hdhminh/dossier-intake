# Integrity Keys

This repository is intentionally share-safe:
- `integrity_private.pem` is not committed.
- only non-sensitive artifacts may be shared.

## Generate Local Key Pair (Windows PowerShell)

```powershell
openssl genrsa -out keys/integrity_private.pem 2048
openssl rsa -in keys/integrity_private.pem -pubout -out keys/integrity_public.pem
```

## Notes

- Keep `keys/integrity_private.pem` local only.
- Never commit private keys, PFX files, or certificate passwords.
- Release build scripts require a local private key to sign integrity manifest.
