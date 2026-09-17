<div align="center">
  <img src="https://raw.githubusercontent.com/0xMe/FreeFire-Api/refs/heads/main/API.png" alt="API Screenshot">
</div>

# FreeFire-Api

FreeFire-Api is a lightweight Python project that interacts with internal Free Fire APIs using compiled Protocol Buffers. It enables structured API communication, making it easier to parse, encode, and serve game-related data such as player profiles, regions, and server details.

## Features

- Interacts directly with Free Fire's internal game APIs.
- Uses Protocol Buffers for serialization and deserialization of network messages.
- Targets OB55 first and automatically retries the last known-good OB54 schema when an upstream schema rejection is detected.
- Supports integrity-checked, versioned schema synchronization from an operator-controlled HTTPS manifest.
- Provides endpoints for player statistics, personal show data, and more.
- Implements encryption for secure API communication.
- Built with Flask for easy RESTful API deployment.

## OB55 compatibility status

The bundled definitions are not a verified native OB55 schema set. The client
attempts OB55 first, but if Garena rejects that request it rolls back to the
last working OB54 release. Check `GET /schema/status`: native target operation
requires `target_release_active` to be `true`; `fallback_active: true` means the
API is working through the OB54 fallback and must not be described as OB55
compatible.

Garena does not publish the protobuf definitions used by this project. Supply a
complete OB55 bundle that you are authorized to use through the integrity-
checked manifest mechanism below. The project deliberately does not scrape,
decompile, or download untrusted/leaked schema files automatically.

## Installation

1. **Clone the repository**
   ```sh
   git clone https://github.com/0xMe/FreeFire-Api.git
   cd FreeFire-Api
   ```

2. **Install dependencies**
   ```sh
   pip install -r requirements.txt
   ```

3. **Configuration**
   - Add your account credentials to `./Configuration/AccountConfiguration.json` for each supported server.
   - Make sure your protobuf files are compiled and available in `Proto/compiled/`.
   - For deployments, set `FREE_FIRE_ACCOUNTS_FILE` to an untracked JSON file instead of committing credentials.

4. **Run the API server**
   ```sh
   python app.py
   ```
   The API will run on `http://0.0.0.0:5000`.

## Automated schema synchronization

Set `SCHEMA_SYNC_MANIFEST_URL` to an operator-controlled HTTPS manifest. The application checks it at startup and every `SCHEMA_SYNC_INTERVAL_SECONDS` (default: 3600). A bundle is activated only after every required schema is downloaded from the same HTTPS origin, its SHA-256 digest matches, `grpc_tools.protoc` compiles the complete set, and all required messages are present.

```json
{
  "schema_version": "2026.09.16-1",
  "release_version": "OB55",
  "files": [
    {
      "name": "MajorLogin.proto",
      "url": "bundles/ob55/MajorLogin.proto",
      "sha256": "64-lowercase-hex-characters"
    }
  ]
}
```

The `files` array must contain all seven schemas listed in `Utilities/schema_sync.py`, including `AccountPersonalShow.proto`. An optional `data_files` array accepts up to 64 checksum-protected JSON definition files (for example UID validation tables or asset metadata) and activates them under `Data/`. Relative URLs resolve against the manifest URL. To authenticate the manifest itself, set `SCHEMA_SYNC_HMAC_KEY` and return its lowercase HMAC-SHA256 digest in the `X-Schema-Signature` response header.

Validated bundles are retained under `.schema-sync/versions/`. Runtime HTTP 400, 415, or 422 schema rejections and protobuf decode mismatches trigger one retry with the previous bundle. The rollback is persisted for subsequent processes.

Diagnostics are written as structured JSON lines to `.schema-sync/schema-sync.log` with rotation. Set `SCHEMA_ALERT_WEBHOOK_URL` to an HTTPS endpoint to receive sanitized synchronization, parsing, and rollback alerts. No credentials, tokens, payloads, or raw upstream responses are logged.

You can also run a one-shot check from a scheduler:

```sh
python -m Utilities.schema_sync
```

Operational endpoints:

- `GET /health` — application and active schema status.
- `GET /schema/status` — target release, active version, compatibility verdict, and fallback version.

No Garena schema feed is bundled with this project. The manifest must point to definitions you are authorized to obtain and redistribute.

### Environment variables

| Variable | Purpose |
| --- | --- |
| `FREE_FIRE_RELEASE_VERSION` | Target release attempted first; defaults to `OB55`. |
| `FREE_FIRE_FALLBACK_RELEASE_VERSION` | Built-in fallback release; defaults to `OB54`. |
| `FREE_FIRE_CLIENT_VERSION` | Client version sent to MajorLogin; defaults to the inspected OB55 build `1.132.1`. |
| `FREE_FIRE_CLIENT_VERSION_CODE` | Android version code sent to MajorLogin; defaults to `2019121228`. |
| `FREE_FIRE_UNITY_VERSION` | Unity request header; defaults to the inspected OB55 value `2018.4.12f1`. |
| `FREE_FIRE_SIGNATURE_MD5` | Public APK signing-certificate MD5 used in the login payload. |
| `FREE_FIRE_MAJOR_LOGIN_URL` | HTTPS MajorLogin endpoint; defaults to the currently reachable `loginbp.ggpolarbear.com/MajorLogin`. |
| `FREE_FIRE_GA_SIGNATURE_VERSION` | Garena `X-GA-SV` request signature version; defaults to `1`. |
| `FREE_FIRE_MAJOR_LOGIN_PREAMBLE_BYTES` | Preferred MajorLogin response offset; defaults to `56`. Variable OB55 framing is scanned only within the first 256 bytes and validated against the token/server URL shape. |
| `FREE_FIRE_AES_KEY_BASE64` | Optional base64-encoded 16-byte request-encryption key; keep it outside source control. |
| `FREE_FIRE_AES_IV_BASE64` | Optional base64-encoded 16-byte request-encryption IV; keep it outside source control. |
| `FREE_FIRE_ACCOUNTS_FILE` | Path to the private regional account configuration. |
| `FREE_FIRE_DEBUG` | Enables size-only debug messages; raw tokens and payloads remain suppressed. |
| `CORS_ORIGINS` | Comma-separated allowed origins; defaults to `*`. |
| `SCHEMA_SYNC_MANIFEST_URL` | HTTPS URL for the versioned schema manifest. |
| `SCHEMA_SYNC_INTERVAL_SECONDS` | Background polling interval. |
| `SCHEMA_SYNC_HMAC_KEY` | Optional shared key for manifest authentication. |
| `SCHEMA_SYNC_ALLOW_DOWNGRADE` | Explicitly permits a manifest release older than the active release; disabled by default. |
| `SCHEMA_ALERT_WEBHOOK_URL` | Optional HTTPS diagnostic alert receiver. |

## Usage

### REST Endpoints

#### Get Player Stats

`GET /get_player_stats`

Query Parameters:
- `server` (default: "IND") — The server region.
- `uid` — The player UID.
- `gamemode` (default: "br") — Game mode (`br`, `cs`).
- `matchmode` (default: "CAREER") — Match mode. (`CAREER`, `NORMAL`, `RANKED`)

Example:
    https://freefire-api-six.vercel.app/get_player_stats?server=ind&uid=11959685790&matchmode=RANKED&gamemode=br

#### Get Player Personal Show

`GET /get_player_personal_show`

Query Parameters:
- `server` (default: "IND") — The server region.
- `uid` — The player UID.
- `need_gallery_info` (optional) — Whether to include gallery info.
- `call_sign_src` (default: 7) — Call sign source.

Example:
    https://freefire-api-six.vercel.app/get_player_personal_show?server=ind&uid=1633864660

#### Search Account By Keyword

`GET /get_search_account_by_keyword`

Query Parameters:
- `server` (default: "IND") — The server region.
- `keyword` — The Keyword.

Example:
    https://freefire-api-six.vercel.app/get_search_account_by_keyword?server=ind&keyword=Hello

### API Responses

Responses are in JSON format. Example error messages are provided for invalid parameters, authentication failures, and data not found.

## Project Structure

- `app.py` — Flask application with REST endpoints.
- `Api/Account.py` — Garena authentication and login functions.
- `Api/InGame.py` — Game data retrieval functions.
- `Utilities/until.py` — Utility functions for encryption and protocol buffer handling.
- `Configuration/` — Contains configuration files, including AES keys and API version.
- `Additional/GenerateAccounts.py` — Automatically Generate `AccountConfiguration.json` (Account Generate).

## Requirements

- Python 3.9 or newer
- Flask
- pycryptodome
- protobuf
- grpcio-tools

Refer to `requirements.txt` for additional dependencies.

Run the built-in test suite with:

```sh
python -m unittest discover -s tests -v
```

## Deployment

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2F0xMe%2FFreeFire-Api)

## Contributing

Feel free to fork and submit pull requests. Open issues for bug reports and feature requests.

## Author

[0xMe](https://github.com/0xMe)
