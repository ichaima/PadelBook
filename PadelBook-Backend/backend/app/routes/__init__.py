def register_blueprints(app):
    from . import (admin, auth, clubs, courts, health, matches, notifications, payments, reservations, users)

    for module in (health, auth, clubs, courts, reservations, matches, payments, users, notifications):
        app.register_blueprint(module.bp, url_prefix="/api")
    app.register_blueprint(admin.bp, url_prefix="/api/admin")
