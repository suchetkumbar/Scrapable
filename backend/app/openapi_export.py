"""Print the API's OpenAPI document as JSON (used to generate the frontend's types)."""

import json
import sys

from backend.app.main import create_app


def main() -> None:
    schema = create_app().openapi()
    json.dump(schema, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
