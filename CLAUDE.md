# Music timeline party game

`PLAN.md` holds the rules and build order, `TECH_STACK.md` the technology choices. Read `DESIGN.md` before touching any screen.

## Git

- Every commit is pushed to the public GitHub repo by `.githooks/post-commit`. Check its output: if the push failed, fix the cause and push again.
- A fresh clone needs `git config core.hooksPath .githooks`.
- Commit each finished build step once its tests pass. The user has approved committing and pushing to `main`.
- The repo is public, so commits use the GitHub no-reply email set in this clone's config.

## Running it

- Load Node first: `. ~/.nvm/nvm.sh`. Without it, the shell finds a different `npm` and no `node`.
- From `server/`: `uv run pytest`, and `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`. It serves `client/dist`, so run `npm run build` in `client/` first.
- Phones reach WSL through a Windows port proxy to the WSL IP, which can change after a restart.
- After changing `server/app/messages.py`, run `npm run types` in `client/`. `src/lib/messages.ts` is generated.
- Client tests: `npm test` in `client/`.
- Browser checks with Playwright need `export LD_LIBRARY_PATH=~/.cache/playwright-libs/usr/lib/x86_64-linux-gnu`. Its system libraries are unpacked there because installing them needs `sudo`.
- The sound test page is at `/#sound-test`. It still has to pass on an iPhone.
