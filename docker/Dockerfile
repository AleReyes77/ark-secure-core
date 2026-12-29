FROM node:26-slim AS panel
WORKDIR /panel
COPY apps/dashboard/package*.json ./
RUN npm ci
COPY apps/dashboard ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /app
RUN useradd --uid 10001 --create-home ark && install -d -o ark -g ark -m 700 /datos
COPY pyproject.toml README.md LICENSE ./
COPY ark ark
COPY labs labs
COPY --from=panel /panel/dist apps/dashboard/dist
RUN pip install --no-cache-dir -e '.[servidor,postgres]'
USER ark
ENV ARK_DATOS=/datos USER=ark PYTHONDONTWRITEBYTECODE=1
EXPOSE 5620
HEALTHCHECK --interval=5s --timeout=3s --retries=10 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5620/api/salud')"]
CMD ["ark", "servir", "--anfitrion", "0.0.0.0"]
