# AI Phone Line – Yemot HaMashiach + Cloudflare Workers AI

## Render deployment

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn main:app --workers 1 --threads 4 --timeout 180`

### Environment Variables

Required:
- `CF_ACCOUNT_ID` – Cloudflare account ID.
- `CF_API_TOKEN` – Cloudflare API token with Workers AI permission.
- `YEMOT_TOKEN` – Yemot system token in the format `system_number:password`, used only to download the caller's recorded WAV file.

Optional:
- `CF_MODEL` – chat model; defaults to `@cf/meta/llama-3.3-70b-instruct-fp8-fast`.
- `CF_STT_MODEL` – transcription model; defaults to `@cf/openai/whisper-large-v3-turbo`.

## Speech transcription flow

1. Yemot records the caller's voice using `mode="record"`.
2. Yemot returns the recording path in the `recording` parameter.
3. The server downloads the WAV using Yemot's `DownloadFile` API and `YEMOT_TOKEN`.
4. The server sends the audio to Cloudflare Workers AI Whisper in Hebrew (`language="he"`).
5. The transcript is passed to the existing chat model.

The chat model remains configurable separately through `CF_MODEL`.

## Yemot

Set the extension API URL to: `https://<service-name>.onrender.com/ai`

## Notes

- Do not commit API tokens to the repository. Add them as environment variables in the hosting service.
- The first deployment should be tested with a short call to confirm that Yemot returns a recording path accessible through `DownloadFile`.
