"""BFP CAMSUR – Emergency Resource Decision Support System (application factory)."""
import logging

from flask import Flask

from .config import BASE_DIR, Config
from .db import close_db, init_db
from .errors import register_errors
from .routes import register_routes
from .security import init_security


def create_app(config=None):
    app = Flask(__name__, root_path=BASE_DIR)  # templates/ and static/ live at the project root
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    if not app.config["TESTING"]:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    init_db(app)
    app.teardown_appcontext(close_db)
    init_security(app)
    register_errors(app)
    register_routes(app)

    @app.cli.command("reset-demo")
    def reset_demo():
        """Delete the database and reload the original demo data."""
        init_db(app, reset=True)
        print("Demo data reset.")

    return app
