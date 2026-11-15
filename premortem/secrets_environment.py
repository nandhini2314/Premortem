"""
premortem/secrets_environment.py

Loads secret configuration (SECRET_KEY, API keys, OAuth credentials) from a .env file at the project
root into django-environ. Keeps secrets out of GitHub: .env is git-ignored, .env.example is tracked.
"""
from pathlib import Path

import environ

env = environ.Env()

BASE_DIR = Path(__file__).resolve().parent.parent
environ.Env.read_env(BASE_DIR / ".env")
