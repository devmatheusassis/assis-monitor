FROM python:3.13-alpine
RUN apk add --no-cache tzdata
RUN pip install --no-cache-dir aiohttp==3.*
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
COPY analise.py app.py atualizacoes.py banco.py casa.py coleta.py conhecimento.py idioma.py traducao.py config.yaml /app/
COPY web /app/web
CMD ["python", "/app/app.py"]
