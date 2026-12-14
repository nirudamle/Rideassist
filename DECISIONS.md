# Decisions
## Three main decisions
1. Entitlements are enforced by data: a customer session's database holds only their rows, so prompt injection cannot reach others.
2. Money is computed in code, so results are repeatable and testable.
3. All policies go in the prompt: five short documents do not justify retrieval, and nothing gets missed.

## Rejected
Vector search (can miss the version or annexure rule); free text-to-SQL on the original file (no isolation); agent frameworks (harder to explain).

## Current weaknesses
Policy numbers and scanned annexures are transcribed by hand. The model can still misword an answer or write wrong SQL.
Identity is self-declared. Free-text masking only catches 10-digit numbers. The database is loaded once per session.

## Next week
Real authentication, an evaluation set run on every change, policy values with effective dates in config, audit logs.
