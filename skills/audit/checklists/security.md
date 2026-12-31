## Security

Use the pillar `security` and always give the CWE. Follow untrusted input from where it enters to where it is used.

- Injection: SQL, command, template, path, deserialization, cross-site scripting.
- Access: missing authentication, missing check of who owns the record, privilege taken from the request.
- Secrets: credentials in code or logs. Give the place and the kind, never the value.
- Cryptography: weak password hashing, predictable random values, certificate checks turned off.
- Requests: server-side requests to an address the user controls, open redirect, missing CSRF protection.
- Configuration: debug mode in production, permissive CORS, public storage, containers running as root.

Before you report, look for the protection that would make the finding false: validation, a framework default, a check in middleware.
