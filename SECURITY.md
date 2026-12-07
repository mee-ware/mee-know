# Security

mee-know reads local markdown and talks to a local Agent Memory service. It has
no telemetry and no cloud calls.

Before publishing a fork or a memory folder:

```bash
gitleaks dir . --redact --no-banner
rg -n "/Users/|/home/|@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|nvapi-|sk-[A-Za-z0-9]|github_pat_" .
```

Remove any real paths, names, email addresses, tokens or customer data before
the first commit. A clean working tree is not enough if an earlier commit still
contains them: start a new repository or rewrite history before pushing.

Report a security issue privately to the maintainers; do not open a public
issue with a live secret.
