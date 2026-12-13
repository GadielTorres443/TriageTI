# Install Frontend Expert: Production-Grade React Patterns (Cross-Agent Guide)

Copy the `frontend-expert/` folder into your coding agent's skills directory.

## 1. Google Antigravity

- **Project-scoped (recommended)**: place `frontend-expert/` at `.agents/skills/frontend-expert/` in your repository root (verified against Antigravity CLI 1.5.21 and built-in `agy-customizations/SKILL.md`).
- **Global (machine-wide)**: place `frontend-expert/` at `~/.gemini/config/skills/frontend-expert/` (documented in built-in `agy-customizations/SKILL.md`; machine-global reload not live-tested in this build).

## 2. Claude Code

- **Project-scoped**: place `frontend-expert/` at `.claude/skills/frontend-expert/` (docs: https://code.claude.com/docs/en/skills).
- **Global**: place `frontend-expert/` at `~/.claude/skills/frontend-expert/` (docs: https://code.claude.com/docs/en/skills).

## 3. OpenAI Codex / Cursor (Not Locally Live-Tested)

- **OpenAI Codex**: place `frontend-expert/` at `.agents/skills/frontend-expert/` (docs: https://developers.openai.com/codex/skills; not locally live-tested by this package).
- **Cursor**: reference `frontend-expert/SKILL.md` from `.cursor/rules/` or `AGENTS.md` (not locally live-tested; confirm discovery path in Cursor docs: https://docs.cursor.com/context/rules).

## 4. Verify Installation (Read-Only)

Run `scripts/verify.sh` using the directory where you installed `frontend-expert`:

```bash
# Antigravity / Codex project install:
bash .agents/skills/frontend-expert/scripts/verify.sh

# Antigravity global install:
bash ~/.gemini/config/skills/frontend-expert/scripts/verify.sh

# Claude Code project install:
bash .claude/skills/frontend-expert/scripts/verify.sh

# Claude Code global install:
bash ~/.claude/skills/frontend-expert/scripts/verify.sh
```
