from . import api, auth, incidents, main, settings


def register_routes(app):
    for module in (auth, main, incidents, settings, api):
        module.register(app)
