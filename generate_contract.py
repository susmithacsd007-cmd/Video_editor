import json
import subprocess
from pathlib import Path
from backend.main import app

subprocess.run(["node", "node_modules/openapi-typescript/bin/cli.js", "-o", "src/schema.ts"],
               input=json.dumps(app.openapi()), text=True, check=True)

