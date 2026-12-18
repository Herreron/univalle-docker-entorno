#!/usr/bin/env python3
"""Wrapper de compatibilidad: redirige al punto de entrada MVC en main.py."""

from main import run_app

if __name__ == "__main__":
    raise SystemExit(run_app())
