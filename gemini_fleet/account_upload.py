"""Upload Consumer attachments through a verified identity and trusted destination."""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from .identities import scoped_eval
from .js_snippets import SCOTTY_UPLOAD_HELPER_JS


def identity_upload_attachment(account_key: str, file_path: str | Path, *,
                               targets: list[dict[str, Any]] | None = None,
                               chunk_bytes: int = 2 * 1024 * 1024) -> dict[str, Any]:
    """Upload once without account-index caching or retrying ambiguous writes."""
    from .backend.rpc import infer_attachment_mime_and_type

    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError("attachment_file_unavailable")
    data = path.read_bytes()
    mime, file_type = infer_attachment_mime_and_type(path)
    config_js = f'''(async () => {{
{SCOTTY_UPLOAD_HELPER_JS}
  delete window.__zedScottyCfg[fleetAccountIndex];
  const config = await getScottyConfig(fleetAccountIndex, true);
  return {{ok:!!config.feed, identityIndex:fleetAccountIndex}};
}})()'''
    config = scoped_eval(account_key, config_js, timeout=45, targets=targets)
    if not isinstance(config, dict) or not config.get("ok") or type(config.get("identityIndex")) is not int:
        raise RuntimeError("attachment_config_unconfirmed")
    index = config["identityIndex"]
    start_js = f'''(async () => {{
{SCOTTY_UPLOAD_HELPER_JS}
  if (fleetAccountIndex !== {index}) return {{ok:false,error:'upload_identity_changed'}};
  const result = await scottyStartSession({{acct:fleetAccountIndex,totalBytes:{len(data)},mimeType:{json.dumps(mime)},requireSessionUrl:true}});
  return {{...result, identityIndex:fleetAccountIndex}};
}})()'''
    start = scoped_eval(account_key, start_js, timeout=45, targets=targets)
    if (not isinstance(start, dict) or not start.get("ok") or not start.get("sessionUrl")
            or type(start.get("identityIndex")) is not int or start["identityIndex"] != index):
        raise RuntimeError("attachment_start_unconfirmed")
    session_url = str(start["sessionUrl"])
    offset, step = 0, max(65536, int(chunk_bytes))
    while True:
        chunk = data[offset:offset + step]
        final = offset + len(chunk) >= len(data)
        encoded = base64.b64encode(chunk).decode("ascii")
        js = f'''(async () => {{
{SCOTTY_UPLOAD_HELPER_JS}
  if (fleetAccountIndex !== {index}) return {{ok:false,error:'upload_identity_changed'}};
  validateScottyUrl({json.dumps(session_url)}, fleetAccountIndex);
  return await scottyUploadChunk({{sessionUrl:{json.dumps(session_url)},offset:{offset},
    b64Chunk:{json.dumps(encoded)},isFinal:{str(final).lower()}}});
}})()'''
        result = scoped_eval(account_key, js, timeout=75, targets=targets)
        if not isinstance(result, dict) or not result.get("ok"):
            raise RuntimeError("attachment_chunk_unconfirmed")
        offset += len(chunk)
        if final:
            blob_id = result.get("blobId")
            if not isinstance(blob_id, str) or not blob_id:
                raise RuntimeError("attachment_blob_unconfirmed")
            return {"name": path.name, "blob": {"fileType": file_type, "mimeType": mime, "blobId": blob_id}}
