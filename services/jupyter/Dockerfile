FROM python:3.12-slim

RUN groupadd --gid 1000 jupyter \
    && useradd --uid 1000 --gid jupyter --create-home --shell /bin/bash jupyter

WORKDIR /workspace/notebooks

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && pip install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

RUN chown -R jupyter:jupyter /workspace

USER jupyter

EXPOSE 8888

CMD ["sh", "-c", "jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --IdentityProvider.token=${JUPYTER_TOKEN}"]
