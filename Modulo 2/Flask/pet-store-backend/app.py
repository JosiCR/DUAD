import logging

from flask import Flask

from cache_manager import CacheManager
from config import Config
from database import configure_database
from errors import register_error_handlers
from jwt_manager import JWTManager
from routes.auth_routes import auth_blueprint
from routes.cart_routes import cart_blueprint
from routes.category_routes import category_blueprint
from routes.invoice_routes import invoice_blueprint
from routes.product_routes import product_blueprint
from routes.user_routes import user_blueprint


def load_jwt_keys(config):
    private_key = config["JWT_PRIVATE_KEY"]
    public_key = config["JWT_PUBLIC_KEY"]

    if private_key and public_key:
        return private_key, public_key

    keys_directory = config["KEYS_DIRECTORY"]
    private_path = keys_directory / "private.pem"
    public_path = keys_directory / "public.pem"

    if not private_path.exists() or not public_path.exists():
        raise RuntimeError(
            "JWT keys not found. Run: python generate_keys.py"
        )

    return (
        private_path.read_text(encoding="utf-8"),
        public_path.read_text(encoding="utf-8"),
    )


def create_app(config_object=Config, cache=None):
    """Application factory: the tests call it with their own config."""
    app = Flask("pet-store-backend")
    app.config.from_object(config_object)
    app.json.sort_keys = False

    configure_database(app.config["DATABASE_URL"])

    private_key, public_key = load_jwt_keys(app.config)
    app.extensions["jwt_manager"] = JWTManager(
        private_key=private_key,
        public_key=public_key,
        access_expiration=app.config["ACCESS_TOKEN_EXPIRATION"],
        refresh_expiration=app.config["REFRESH_TOKEN_EXPIRATION"],
    )

    app.extensions["cache"] = cache or CacheManager.from_config(
        host=app.config["REDIS_HOST"],
        port=app.config["REDIS_PORT"],
        password=app.config["REDIS_PASSWORD"],
    )

    for blueprint in (
        auth_blueprint,
        user_blueprint,
        category_blueprint,
        product_blueprint,
        cart_blueprint,
        invoice_blueprint,
    ):
        app.register_blueprint(blueprint)

    register_error_handlers(app)

    return app


if __name__ == "__main__":
    # Shows the cache HIT / MISS / INVALIDATED messages in the console.
    logging.basicConfig(level=logging.INFO)
    create_app().run(debug=True)
