"""WSGI entry point for a single-process deployment.

Run one process (the worker and calibration cache are process-local):

    waitress-serve --listen=127.0.0.1:5010 wsgi:application

or:

    gunicorn --workers 1 --threads 4 --bind 127.0.0.1:5010 wsgi:application

Do not increase the number of worker processes: the model runtime and job
journal are intentionally single-owner.
"""

from app import create_app

application = create_app()
