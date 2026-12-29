"""A local-only Phase 4 walkthrough. Copy only the token from each Mailpit email."""

from getpass import getpass
from secrets import token_urlsafe
from uuid import uuid4

from httpx import Client


def main() -> None:
    email = f"phase4-{uuid4().hex[:12]}@example.com"
    password = token_urlsafe(32)
    creds = {"email": email, "password": password}
    print("Use Mailpit at http://localhost:8025 for", email)
    with Client(base_url="http://localhost:8000/api/v1/", timeout=20) as client:

        def call(path, expected, data=None, *, method="POST", headers=None):
            r = client.request(method, path, json=data, headers=headers)
            print(method, path, r.status_code)
            if r.status_code != expected:
                raise SystemExit(f"Expected {expected}. Check your server and Mailpit settings.")
            return r

        call("auth/register", 201, creds)
        token = getpass("Paste the verification value after #token= (hidden): ").strip()
        call("auth/verify-email", 204, {"token": token})
        call("auth/login", 200, creds)
        access = call("auth/refresh", 200).json()["access_token"]
        headers = {"Authorization": f"Bearer {access}"}
        me = call("users/me", 200, method="GET", headers=headers).json()
        if not me["is_verified"] or me["email"] != email:
            raise SystemExit("Unexpected profile.")
        call("auth/forgot-password", 202, {"email": email})
        reset = getpass("Paste the reset value after #token= (hidden): ").strip()
        creds["password"] = token_urlsafe(32)
        payload = {"token": reset, "new_password": creds["password"]}
        call("auth/reset-password", 204, payload)
        call("auth/reset-password", 422, payload)
        call("auth/refresh", 401)
        call("auth/login", 200, creds)
        call("auth/logout", 204)
        call("auth/refresh", 401)
        access = call("auth/login", 200, creds).json()["access_token"]
        headers = {"Authorization": f"Bearer {access}"}
        current = call("users/me", 200, method="GET", headers=headers).json()
        if current["id"] != me["id"] or current["email"] != email:
            raise SystemExit("Unexpected account, skipping cleanup.")
        call("users/me", 204, method="DELETE", headers=headers)
        print("Success. Removed the temporary account created by this run.")


if __name__ == "__main__":
    main()
