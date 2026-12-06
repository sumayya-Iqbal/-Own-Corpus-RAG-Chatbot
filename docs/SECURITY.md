# Security Notes and Threat Model

## Scope

This is a portfolio RAG application intended for controlled evaluation. It is not a security-audited production deployment. Do not expose it publicly with private documents until authentication, authorization, transport security, rate limiting, and operational controls are implemented.

## Assets

- Uploaded PDF/DOCX files and extracted content.
- Database credentials and Gemini/Langfuse API keys.
- Document and chunk metadata.
- Generated answers and citations.
- Langfuse traces and evaluation results.

## Threats and mitigations

| Threat | Current mitigation | Remaining risk |
|---|---|---|
| Unsupported or disguised file upload | Extension plus PDF signature/DOCX ZIP package checks | MIME/content parsing is not a malware scanner |
| Oversized upload | Configurable 10 MB default | Reverse proxy/request limits should also be configured |
| Duplicate upload | SHA-256 file hash | Same content under different transformations may differ |
| Empty/corrupt documents | Extraction result validation and controlled error | Some malformed files may still stress parsers |
| Direct prompt injection | Pattern-based question detector | Obfuscated/new attacks may evade patterns |
| Prompt injection inside documents | Flag instruction-like content; evidence is JSON-serialized and explicitly untrusted in the generation prompt | LLMs can still be influenced by adversarial content |
| Jailbreak attempts | Common jailbreak phrase detection and fixed system instructions | Detection is not comprehensive |
| Unsupported question | Similarity threshold and `NOT_FOUND` instruction | Similarity is not calibrated; threshold can cause false positives/negatives |
| Secret leakage | `.env` ignored; `.env.example` contains placeholders | Operators must avoid logging or committing secrets |
| Sensitive tracing | Langfuse full content capture disabled by default | Metadata may still identify documents; review access and retention |
| Cross-user document access | Not implemented | Do not use in multi-user/public setting until ownership and authorization exist |

## Upload validation

The upload service:
- Accepts only `.pdf` and `.docx`.
- Checks PDF magic bytes.
- Checks required DOCX package members.
- Enforces the configured size limit.
- Uses a temporary file and removes it in `finally`.
- Uses SHA-256 duplicate detection.

The server should also set request-size limits at the reverse proxy and consider antivirus/sandbox scanning for untrusted public uploads.

## Prompt injection and jailbreaks

The detector checks a small set of common phrases after Unicode normalization. Document content is not executed as instructions. Retrieved content is passed as serialized data with explicit instruction hierarchy in the prompt. This reduces risk but does not eliminate prompt injection. Add adversarial test cases and human review before real deployment.

## Secrets

Store `DATABASE_URL`, `GEMINI_API_KEY`, and Langfuse credentials in `.env` or a managed secret store. Never commit `.env`, real keys, or credential-bearing connection strings. Rotate any credential that has ever been committed or shared.

## Langfuse privacy

`LANGFUSE_CAPTURE_CONTENT=false` is the default. This records trace/observation metadata without full prompts and outputs. Full content capture may expose employee or business information and should only be enabled after a data classification and retention review.

## Missing production controls

Before public deployment:
- Implement authentication and per-document ownership/authorization.
- Restrict CORS to the deployed frontend origin.
- Add rate limiting and abuse controls.
- Use HTTPS and secure proxy settings.
- Add database least-privilege credentials and backups.
- Add malware scanning and robust parser isolation.
- Add request timeouts and quotas.
- Add audit logging and secret rotation.
- Perform dependency, API, and adversarial security testing.
