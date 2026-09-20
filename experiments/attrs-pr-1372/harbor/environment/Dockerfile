FROM python:3.13.7-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN git clone https://github.com/python-attrs/attrs.git . \
    && git checkout ee0f19b696c60064c58cdc08b3265aef56d49ff8 \
    && git remote remove origin \
    && pip install --no-cache-dir -e . pytest hypothesis
