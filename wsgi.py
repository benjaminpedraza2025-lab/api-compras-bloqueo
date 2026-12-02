"""Punto de entrada para servidores WSGI (PythonAnywhere, gunicorn, etc.)."""
from app import create_app

application = create_app()
