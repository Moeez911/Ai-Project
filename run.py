import os

from app import create_app
from app.services.weekly import start_weekly

app = create_app()

# In debug mode Flask starts this file twice. Only the second one is the real website.
if __name__ != "__main__" or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
    start_weekly(app)

if __name__ == "__main__":
    app.run(debug=True)
