"""Development launcher for the VOLT Flask application."""

import sys
from pathlib import Path


# Allow ``python app.py`` without requiring an editable package installation.
SOURCE_DIR = Path(__file__).resolve().parent / 'src'
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from volt.bootstrap import app, settings


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=settings.server_port)
