FROM python:3.12-slim

RUN groupadd --gid 1000 monitor \
    && useradd --uid 1000 --gid monitor --create-home --shell /bin/bash monitor

WORKDIR /usr/src/app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY templates/ ./templates/

RUN chown -R monitor:monitor /usr/src/app

USER monitor

EXPOSE 8000

CMD ["python", "app.py"]
