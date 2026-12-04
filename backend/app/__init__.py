from flask import Flask
from flask_cors import CORS
from .database import init_db


def create_app():
    app = Flask(__name__)
    CORS(app)
    app.config["DATABASE"] = "clinical_dss.db"
    init_db(app)

    from .routes.assessment import assessment_bp
    from .routes.symptoms import symptoms_bp
    from .routes.prediction import prediction_bp
    from .routes.evidence import evidence_bp
    from .routes.recommendation import recommendation_bp
    from .routes.alerts import alerts_bp
    from .routes.history import history_bp
    from .routes.conversation import conversation_bp

    app.register_blueprint(assessment_bp, url_prefix="/api/assessment")
    app.register_blueprint(symptoms_bp, url_prefix="/api/symptoms")
    app.register_blueprint(prediction_bp, url_prefix="/api/prediction")
    app.register_blueprint(evidence_bp, url_prefix="/api/evidence")
    app.register_blueprint(recommendation_bp, url_prefix="/api/recommendation")
    app.register_blueprint(alerts_bp, url_prefix="/api/alerts")
    app.register_blueprint(history_bp, url_prefix="/api/history")
    app.register_blueprint(conversation_bp, url_prefix="/api/conversation")

    return app
