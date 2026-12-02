from flask import jsonify, render_template, request

ERRORS = {400: ("Request could not be verified", "Your session may have expired. Reload the page and try again."),
          403: ("Access denied", "Your role does not have permission to open this page or perform this action."),
          404: ("Page not found", "The page you are looking for does not exist or was moved."),
          405: ("Method not allowed", "That action is not available here."),
          413: ("Request too large", "The data you sent is too large."),
          500: ("Something went wrong", "An unexpected error occurred. Please try again.")}


def register_errors(app):
    def handle(e):
        code = getattr(e, "code", 500)
        title, msg = ERRORS.get(code, ERRORS[500])
        if request.path.startswith("/api/"):
            return jsonify(error=msg), code
        return render_template("error.html", code=code, title=title, message=msg), code

    for code in ERRORS:
        app.register_error_handler(code, handle)
