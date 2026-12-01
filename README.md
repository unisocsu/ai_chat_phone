# AI Phone Line – Yemot HaMashiach + Cloudflare Workers AI

## Render
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn main:app --workers 1 --threads 4 --timeout 120`
- Environment Variables:
  - `CF_ACCOUNT_ID` – Cloudflare account ID
  - `CF_API_TOKEN` – Cloudflare API token (Workers AI permission)
  - `CF_MODEL` – optional, default `@cf/meta/llama-3.3-70b-instruct-fp8-fast`

## Yemot
Set the extension API URL to: `https://<service-name>.onrender.com/ai`
