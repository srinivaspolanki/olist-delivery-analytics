"""Ask for the PostgreSQL password, test it, and save it to .env.

The password is not shown while you type. The .env file is listed in
.gitignore, so it is never uploaded to GitHub.
"""
from getpass import getpass

import psycopg

from db import DEFAULTS, ENV_FILE, connect

print()
print("Type the PostgreSQL password you chose during the install, then press Enter.")
print("Nothing appears while you type. That is normal.")
print()

for attempt in range(5):
    password = getpass("PostgreSQL password: ")
    try:
        connect("postgres", password=password).close()
    except psycopg.OperationalError as error:
        if "password authentication failed" in str(error) or "no password" in str(error):
            print("That password was not accepted. Please try again.\n")
            continue
        print(f"Could not connect to PostgreSQL: {error}")
        raise SystemExit(1)
    values = {**DEFAULTS, "PGPASSWORD": password}
    ENV_FILE.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    print("\nSUCCESS: connected to PostgreSQL. Next, run: python run_all.py")
    break
else:
    print("Five attempts failed. Check the password you chose when installing PostgreSQL.")
    raise SystemExit(1)
