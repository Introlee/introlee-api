"""Print a fresh A-03 service keypair. Writes nothing: paste the private key
into this repo's .env and the public key into inroad-sourcing's .env.
`--admin` prints the separate key of the admin deployment instead."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from app.core.service_tokens import generate_keypair


def main(argv: Sequence[str] = ()) -> None:
    parser = argparse.ArgumentParser(description="Print a fresh service keypair")
    parser.add_argument("--admin", action="store_true", help="a key for the admin deployment")
    key_id, private_key, public_key = generate_keypair()
    if parser.parse_args(argv).admin:
        print("# The admin deployment of inroad-api")
        print(f"INROAD_ADMIN_SERVICE_TOKEN_KEY_ID={key_id}")
        print(f"INROAD_ADMIN_SERVICE_TOKEN_PRIVATE_KEY={private_key}")
        print()
        print("# Add this entry to the SERVICE_AUTH_TRUSTED_ISSUERS list that inroad-sourcing,")
        print("# inroad-intelligence and inroad-agents already have. Keep the other entries.")
        entry = {
            "issuer": "inroad-admin",
            "subjects": ["inroad-admin"],
            "keys": {key_id: public_key},
        }
        print(json.dumps(entry))
        return
    print("# inroad-api/.env")
    print(f"INROAD_SERVICE_TOKEN_KEY_ID={key_id}")
    print(f"INROAD_SERVICE_TOKEN_PRIVATE_KEY={private_key}")
    print()
    print("# inroad-sourcing/.env (public key only)")
    trusted = [{"issuer": "inroad-api", "subjects": ["inroad-api"], "keys": {key_id: public_key}}]
    print(f"SERVICE_AUTH_TRUSTED_ISSUERS='{json.dumps(trusted)}'")


if __name__ == "__main__":
    main(sys.argv[1:])
