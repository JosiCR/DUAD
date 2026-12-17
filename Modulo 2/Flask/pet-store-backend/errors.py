from flask import jsonify
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Error with an HTTP status code and a message for the client."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class BadRequestError(ApiError):
    def __init__(self, message):
        super().__init__(400, message)


class UnauthorizedError(ApiError):
    def __init__(self, message="Authentication required"):
        super().__init__(401, message)


class ForbiddenError(ApiError):
    def __init__(self, message="You do not have permission to do this"):
        super().__init__(403, message)


class NotFoundError(ApiError):
    def __init__(self, message):
        super().__init__(404, message)


class ConflictError(ApiError):
    def __init__(self, message):
        super().__init__(409, message)


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return jsonify(error=error.message), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        # 404 (route not found), 405 (method not allowed), etc. as JSON.
        return jsonify(error=error.description), error.code

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error):
        app.logger.exception("Database error")
        return jsonify(error="A database error occurred"), 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unexpected error")
        return jsonify(error="Internal server error"), 500
