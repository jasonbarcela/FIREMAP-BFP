"""Production entry point, e.g.  waitress-serve --listen=0.0.0.0:8000 wsgi:app"""
from bfp import create_app

app = create_app()
