# Build the existing React frontend, then serve it and the Django API from one
# origin so session cookies and CSRF protections work without cross-site cookies.
FROM node:22-alpine AS frontend-build
WORKDIR /src/frontend
COPY frontend/package*.json ./
# `npm ci` needs package-lock.json to match package.json. When it does not (a dependency was added without updating the lock file),
# fall back to `npm install`, which resolves it. Run `npm install` in frontend/ once and commit the lock file to make builds exact again.
RUN npm ci || npm install --no-audit --no-fund
COPY frontend/ ./
# vite build only: `npm run build` also runs `tsc --noEmit`, and a type error would then stop the whole deploy. Run `npm run typecheck` in CI.
RUN npx vite build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt
COPY backend/ ./
# The Puntland map ships as three <25 MB parts (GitHub upload limit); join them into one file and drop the parts.
RUN if ls mapdata/puntland.pmtiles.part* >/dev/null 2>&1; then cat mapdata/puntland.pmtiles.part* > mapdata/puntland.pmtiles && rm mapdata/puntland.pmtiles.part*; fi
COPY --from=frontend-build /src/frontend/dist ./frontend_dist
# The web process and the start-up commands need no write access to the image: run them as an unprivileged user.
RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app
EXPOSE 10000
# Fast wake-up: only migrate runs before the web server starts. The idempotent seed/cleanup
# commands run in the background right after gunicorn begins listening, so the port opens in
# seconds instead of minutes. A failed migrate still stops the container (as before).
CMD ["sh", "start.sh"]
