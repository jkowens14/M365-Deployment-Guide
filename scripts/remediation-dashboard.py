#!/usr/bin/env python3
"""Serve a local, editable remediation dashboard for a tenant tracker."""

from __future__ import annotations

import argparse
import sys
import json
import re
import threading
from datetime import date
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
TENANTS = ROOT / "Brownfield" / "Tenants"
START = "<!-- MAESTER-MANAGED:START -->"
END = "<!-- MAESTER-MANAGED:END -->"
PRIORITIES = ("P1", "P2", "P3", "P4")
STATUSES = ("Not Started", "In Progress", "Validation Pending", "Complete", "Reopened")
EDITABLE_FIELDS = {
    "Suggested Priority": "priority",
    "Owner": "owner",
    "Status": "status",
    "Target Date": "targetDate",
    "Validation Evidence": "evidence",
}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 64 * 1024
LOCK = threading.RLock()


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tenant-key",
        help="Tenant folder name under Brownfield/Tenants (auto-selected if there is only one)",
    )
    parser.add_argument("--port", type=int, default=8765)
    return parser.parse_args()


def resolve_tracker(tenant_key: str | None) -> Path:
    if tenant_key:
        key = re.sub(r"[^A-Za-z0-9.-]+", "-", tenant_key).strip(".-").lower()
        if not key:
            raise ValueError("Invalid tenant key")
        tenant = TENANTS / key
    else:
        tenants = sorted(path for path in TENANTS.glob("*") if path.is_dir())
        if len(tenants) != 1:
            raise ValueError(
                "Specify --tenant-key; automatic selection requires exactly one tenant folder"
            )
        tenant = tenants[0]
    tracker = tenant / "Assessments" / "Remediation-Tracker.md"
    if not tracker.is_file():
        raise FileNotFoundError(f"Remediation tracker not found: {tracker}")
    return tracker


def split_markdown_row(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    cells = []
    current = []
    escaped = False
    for character in value:
        if escaped:
            current.append(character)
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
    if escaped:
        current.append("\\")
    cells.append("".join(current).strip())
    return cells


def markdown_cell(value: str) -> str:
    return re.sub(r"[\r\n]+", " ", str(value)).replace("|", r"\|").strip()


def find_managed_table(lines: list[str]):
    try:
        start = next(index for index, line in enumerate(lines) if line.strip() == START)
        end = next(
            index
            for index in range(start + 1, len(lines))
            if lines[index].strip() == END
        )
    except StopIteration as error:
        raise ValueError("Tracker is missing its Maester-managed section") from error

    header_index = None
    for index in range(start + 1, end):
        if lines[index].startswith("|") and "Maester Test ID" in lines[index]:
            header_index = index
            break
    if header_index is None or header_index + 1 >= end:
        raise ValueError("Tracker is missing the managed remediation table")

    headers = split_markdown_row(lines[header_index])
    row_indices = []
    rows = []
    for index in range(header_index + 2, end):
        if not lines[index].startswith("|"):
            break
        cells = split_markdown_row(lines[index])
        if len(cells) != len(headers):
            continue
        row_indices.append(index)
        rows.append(dict(zip(headers, cells)))
    return start, end, header_index, headers, row_indices, rows


def load_tracker(tracker: Path):
    text = tracker.read_text(encoding="utf-8")
    lines = text.splitlines()
    _, _, _, _, _, rows = find_managed_table(lines)
    items = []
    for row in rows:
        items.append({
            "testId": row.get("Maester Test ID", ""),
            "findingId": row.get("Finding ID", ""),
            "riskId": row.get("Risk ID", ""),
            "title": row.get("Finding", ""),
            "priority": row.get("Suggested Priority", "P4"),
            "owner": row.get("Owner", ""),
            "status": row.get("Status", ""),
            "targetDate": row.get("Target Date", ""),
            "evidence": row.get("Validation Evidence", ""),
            "latestResult": row.get("Latest Maester Result", ""),
            "reference": row.get("Reference", ""),
        })
    return text, lines, items


def update_summary(lines: list[str], items: list[dict]) -> None:
    heading = next(
        (index for index, line in enumerate(lines) if line.strip() == "## Summary"),
        None,
    )
    if heading is None:
        return
    table_start = next(
        (index for index in range(heading + 1, len(lines)) if lines[index].startswith("|")),
        None,
    )
    if table_start is None:
        return
    table_end = table_start
    while table_end < len(lines) and lines[table_end].startswith("|"):
        table_end += 1

    counts = {
        priority: {"Total": 0, "Open": 0, "In Progress": 0, "Validation Pending": 0, "Complete": 0}
        for priority in PRIORITIES
    }
    for item in items:
        priority = item["priority"]
        if priority not in counts:
            continue
        row = counts[priority]
        row["Total"] += 1
        if item["status"] in {"Complete", "Closed"}:
            row["Complete"] += 1
        elif item["status"] == "In Progress":
            row["In Progress"] += 1
        elif item["status"] == "Validation Pending":
            row["Validation Pending"] += 1
        else:
            row["Open"] += 1

    headers = ["Priority", "Total", "Open", "In Progress", "Validation Pending", "Complete"]
    table = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for priority in PRIORITIES:
        table.append(
            "| "
            + " | ".join([priority] + [str(counts[priority][name]) for name in headers[1:]])
            + " |"
        )
    lines[table_start:table_end] = table


def save_item(tracker: Path, test_id: str, changes: dict) -> list[dict]:
    with LOCK:
        _, lines, items = load_tracker(tracker)
        _, _, _, headers, row_indices, rows = find_managed_table(lines)
        item_index = next(
            (index for index, row in enumerate(rows) if row.get("Maester Test ID") == test_id),
            None,
        )
        if item_index is None:
            raise KeyError(f"Unknown Maester Test ID: {test_id}")

        updates = {}
        for markdown_name, api_name in EDITABLE_FIELDS.items():
            if api_name not in changes:
                continue
            value = str(changes[api_name]).strip()
            if len(value) > (1000 if api_name == "evidence" else 160):
                raise ValueError(f"{api_name} is too long")
            if api_name == "priority" and value not in PRIORITIES:
                raise ValueError("Priority must be P1, P2, P3, or P4")
            if api_name == "status" and value not in STATUSES:
                raise ValueError("Unsupported remediation status")
            if api_name == "targetDate" and value:
                try:
                    date.fromisoformat(value)
                except ValueError as error:
                    raise ValueError("Target date must use YYYY-MM-DD") from error
            updates[markdown_name] = markdown_cell(value)

        rows[item_index].update(updates)
        row_index = row_indices[item_index]
        lines[row_index] = "| " + " | ".join(
            markdown_cell(rows[item_index].get(header, "")) for header in headers
        ) + " |"

        items[item_index].update({
            EDITABLE_FIELDS[markdown_name]: value
            for markdown_name, value in updates.items()
        })
        update_summary(lines, items)
        temporary = tracker.with_suffix(".md.tmp")
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        temporary.replace(tracker)
        return load_tracker(tracker)[2]


def safe_upload_filename(filename: str) -> str:
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip(".-_")
    if not filename:
        raise ValueError("Choose a file with a valid name")
    return filename[:180]


def save_evidence(tracker: Path, test_id: str, filename: str, content: bytes) -> list[dict]:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Evidence files must be 8 MB or smaller")

    with LOCK:
        return _save_evidence_locked(tracker, test_id, filename, content)


def _save_evidence_locked(
    tracker: Path,
    test_id: str,
    filename: str,
    content: bytes,
) -> list[dict]:
    _, _, items = load_tracker(tracker)
    if not any(item["testId"] == test_id for item in items):
        raise KeyError(f"Unknown Maester Test ID: {test_id}")

    slug = re.sub(r"[^A-Za-z0-9]+", "-", test_id).strip("-")
    tenant_root = tracker.parent.parent
    evidence_root = tenant_root / "Evidence"
    evidence_root.mkdir(parents=True, exist_ok=True)
    if evidence_root.resolve().parent != tenant_root.resolve():
        raise ValueError("Evidence directory must remain inside the tenant folder")

    evidence_folder = evidence_root / f"REM-MAE-{slug}"
    evidence_folder.mkdir(exist_ok=True)
    if evidence_folder.resolve().parent != evidence_root.resolve():
        raise ValueError("Remediation evidence folder must remain inside Evidence")

    safe_name = safe_upload_filename(filename)
    path = evidence_folder / safe_name
    stem, suffix = path.stem, path.suffix
    counter = 2
    while True:
        try:
            with path.open("xb") as evidence_file:
                evidence_file.write(content)
            break
        except FileExistsError:
            path = evidence_folder / f"{stem}-{counter}{suffix}"
            counter += 1

    relative_link = f"[{path.name}](../Evidence/REM-MAE-{slug}/{path.name})"
    current_evidence = next(item["evidence"] for item in items if item["testId"] == test_id)
    evidence = f"{current_evidence} <br> {relative_link}" if current_evidence else relative_link
    try:
        return save_item(tracker, test_id, {"evidence": evidence})
    except (OSError, ValueError, KeyError):
        path.unlink(missing_ok=True)
        raise


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Remediation Tracker</title>
<style>
:root{color-scheme:light;--ink:#172b4d;--muted:#5e6c84;--line:#dfe1e6;--blue:#0052cc;--bg:#f4f5f7;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header{background:#fff;border-bottom:1px solid var(--line);padding:16px 24px;position:sticky;top:0;z-index:2}
h1{font-size:21px;margin:0 0 4px}header p{margin:0;color:var(--muted)}
main{max-width:1450px;margin:20px auto;padding:0 18px;display:grid;grid-template-columns:minmax(0,1.7fr) minmax(330px,.8fr);gap:18px}
.card{background:var(--white);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.toolbar{display:flex;gap:8px;padding:12px;border-bottom:1px solid var(--line);flex-wrap:wrap}
input,select,textarea,button{font:inherit;border:1px solid #b3bac5;border-radius:5px;padding:8px;background:#fff;color:var(--ink)}
input[type=search]{flex:1;min-width:190px}button{background:var(--blue);border-color:var(--blue);color:#fff;font-weight:600;cursor:pointer}button:disabled{opacity:.55;cursor:default}
.stats{padding:10px 14px;color:var(--muted);border-bottom:1px solid var(--line)}
.table-wrap{overflow:auto;max-height:calc(100vh - 205px)}table{width:100%;border-collapse:collapse;min-width:760px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #ebecf0;vertical-align:top}
th{position:sticky;top:0;background:#fafbfc;color:var(--muted);font-size:12px;z-index:1}
tr.item{cursor:pointer}tr.item:hover{background:#f4f8ff}tr.item.selected{background:#e9f2ff}
tr.group td{background:#f4f5f7;color:#344563;font-weight:700;padding-top:12px}
.pill{display:inline-block;border-radius:12px;padding:2px 8px;background:#ebecf0;font-size:12px;white-space:nowrap}
.P1{background:#ffebe6;color:#ae2e24}.P2{background:#fff4e5;color:#974f0c}.P3{background:#e3fcef;color:#216e4e}.P4{background:#e9f2ff;color:#0747a6}
.detail{padding:16px;position:sticky;top:94px;align-self:start}.detail h2{font-size:18px;margin:0 0 4px}.meta{color:var(--muted);margin:0 0 14px}
.field{display:block;margin:12px 0}.field span{display:block;font-weight:600;margin-bottom:4px}.field input,.field select,.field textarea{width:100%}
.field textarea{min-height:76px;resize:vertical}.links{display:flex;gap:12px;margin:10px 0;color:var(--blue)}.links a{color:var(--blue);overflow-wrap:anywhere}
.hint{font-size:12px;color:var(--muted)}#message{min-height:20px;color:#216e4e;margin-top:8px}
.empty{padding:24px;color:var(--muted)}@media(max-width:950px){main{grid-template-columns:1fr}.detail{position:static}.table-wrap{max-height:55vh}}
</style>
</head>
<body>
<header><h1>Tenant remediation tracker</h1><p>Filter findings, select one to review or edit, and save directly to the tenant Markdown tracker.</p></header>
<main>
  <section class="card">
    <div class="toolbar">
      <input id="search" type="search" placeholder="Search finding, test ID, owner…">
      <select id="priority"><option value="">All priorities</option><option>P1</option><option>P2</option><option>P3</option><option>P4</option></select>
      <select id="status"><option value="">All statuses</option><option>Not Started</option><option>In Progress</option><option>Validation Pending</option><option>Complete</option><option>Reopened</option></select>
    </div>
    <div class="stats" id="stats">Loading tracker…</div>
    <div class="table-wrap"><table><thead><tr><th>Priority</th><th>Finding</th><th>Status</th><th>Owner</th><th>Target</th></tr></thead><tbody id="rows"></tbody></table></div>
  </section>
  <aside class="card detail" id="detail"><div class="empty">Select a remediation item to see details.</div></aside>
</main>
<script>
let items=[];let selectedId=null;
const byId=id=>document.getElementById(id);
function node(tag,text,className){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(className)el.className=className;return el}
async function load(){const response=await fetch('/api/items');if(!response.ok)throw new Error(await response.text());items=await response.json();render();if(selectedId)showDetail(selectedId)}
function filtered(){const q=byId('search').value.toLowerCase();const p=byId('priority').value;const s=byId('status').value;return items.filter(x=>(!p||x.priority===p)&&(!s||x.status===s)&&(!q||[x.testId,x.findingId,x.title,x.owner].join(' ').toLowerCase().includes(q)))}
function render(){const body=byId('rows');body.replaceChildren();const rows=filtered();byId('stats').textContent=`${rows.length} shown · ${items.length} total`;
 if(!rows.length){const tr=node('tr');const td=node('td','No matching remediation items.','empty');td.colSpan=5;tr.append(td);body.append(tr);return}
 for(const p of ['P1','P2','P3','P4']){const group=rows.filter(x=>x.priority===p);if(!group.length)continue;const heading=node('tr',undefined,'group');const cell=node('td',`${p} · ${group.length} item${group.length===1?'':'s'}`);cell.colSpan=5;heading.append(cell);body.append(heading);
  for(const item of group){const tr=node('tr',undefined,`item${item.testId===selectedId?' selected':''}`);tr.addEventListener('click',()=>showDetail(item.testId));const pcell=node('td');pcell.append(node('span',p,`pill ${p}`));tr.append(pcell);tr.append(node('td',item.title));tr.append(node('td',item.status));tr.append(node('td',item.owner||'Unassigned'));tr.append(node('td',item.targetDate));body.append(tr)}
 }
}
function showDetail(testId){selectedId=testId;const item=items.find(x=>x.testId===testId);if(!item)return;render();const pane=byId('detail');pane.replaceChildren();
 pane.append(node('h2',item.title));pane.append(node('p',`${item.findingId} · ${item.testId}`,'meta'));
 const links=node('div',undefined,'links');if(item.reference){const a=node('a','Maester test');a.href=item.reference.match(/\((https?:\/\/[^)]+)\)/)?.[1]||'#';a.target='_blank';a.rel='noopener noreferrer';links.append(a)}if(item.riskId){const a=node('a',item.riskId);a.href=`Risk-Register.md#${encodeURIComponent(item.riskId)}`;links.append(a)}pane.append(links);
 const form=node('form');form.id='editForm';
 const field=(label,id,value,type='text',options)=>{const wrapper=node('label',undefined,'field');wrapper.append(node('span',label));let input;if(type==='select'){input=node('select');for(const opt of options){const o=node('option',opt);o.value=opt;input.append(o)}}else{input=node('input');input.type=type}input.id=id;input.value=value||'';wrapper.append(input);form.append(wrapper)};
 field('Suggested priority','editPriority',item.priority,'select',['P1','P2','P3','P4']);
 field('Owner','editOwner',item.owner);
 field('Status','editStatus',item.status,'select',['Not Started','In Progress','Validation Pending','Complete','Reopened']);
 field('Target date','editDate',item.targetDate,'date');
 const ev=node('label',undefined,'field');ev.append(node('span','Validation evidence'));const textarea=node('textarea');textarea.id='editEvidence';textarea.value=item.evidence||'';textarea.placeholder='Paste an evidence folder or file link, plus a short note if useful.';ev.append(textarea);ev.append(node('small','The evidence folder is under this tenant’s Evidence directory. Uploads are limited to 8 MB.','hint'));form.append(ev);
 const uploadField=node('label',undefined,'field');uploadField.append(node('span','Upload evidence file'));const fileInput=node('input');fileInput.type='file';fileInput.id='evidenceFile';uploadField.append(fileInput);form.append(uploadField);
 const button=node('button','Save changes');button.type='submit';form.append(button);const uploadButton=node('button','Upload evidence');uploadButton.type='button';uploadButton.style.marginLeft='8px';form.append(uploadButton);pane.append(form);const message=node('div');message.id='message';pane.append(message);
 uploadButton.addEventListener('click',async()=>{const file=fileInput.files[0];if(!file){message.textContent='Choose a file to upload.';return}uploadButton.disabled=true;message.textContent='Uploading…';try{const data=new FormData();data.append('file',file);const response=await fetch(`/api/evidence?testId=${encodeURIComponent(testId)}`,{method:'POST',body:data});if(!response.ok){const result=await response.json();throw new Error(result.error||'Upload failed')}items=await response.json();render();showDetail(testId);byId('message').textContent=`Uploaded ${file.name} and added its evidence link.`}catch(error){message.textContent=error.message}finally{uploadButton.disabled=false}});
 form.addEventListener('submit',async event=>{event.preventDefault();button.disabled=true;message.textContent='Saving…';try{const response=await fetch('/api/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({testId,priority:byId('editPriority').value,owner:byId('editOwner').value,status:byId('editStatus').value,targetDate:byId('editDate').value,evidence:byId('editEvidence').value})});if(!response.ok)throw new Error(await response.text());items=await response.json();render();showDetail(testId);byId('message').textContent='Saved to Remediation-Tracker.md'}catch(error){message.textContent=error.message}finally{button.disabled=false}});
}
for(const id of ['search','priority','status'])byId(id).addEventListener('input',render);
load().catch(error=>{byId('stats').textContent=`Could not load tracker: ${error.message}`});
</script>
</body>
</html>"""


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_handler(tracker: Path, expected_port: int):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RemediationDashboard/1.0"

        def send_body(self, status: int, content_type: str, body: bytes):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'unsafe-inline'; "
                "script-src 'unsafe-inline'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status: int, value):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_body(status, "application/json; charset=utf-8", body)

        def do_GET(self):
            route = urlparse(self.path).path
            if route == "/":
                self.send_body(200, "text/html; charset=utf-8", HTML.encode("utf-8"))
                return
            if route == "/api/items":
                try:
                    with LOCK:
                        _, _, items = load_tracker(tracker)
                    self.send_json(200, items)
                except (OSError, ValueError) as error:
                    self.send_json(500, {"error": str(error)})
                return
            self.send_json(404, {"error": "Not found"})

        def do_POST(self):
            route = urlparse(self.path)
            if route.path not in {"/api/update", "/api/evidence"}:
                self.send_json(404, {"error": "Not found"})
                return
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin", "")
            if host not in {f"127.0.0.1:{expected_port}", f"localhost:{expected_port}"}:
                self.send_json(403, {"error": "Unexpected host"})
                return
            if origin not in {
                f"http://127.0.0.1:{expected_port}",
                f"http://localhost:{expected_port}",
            }:
                self.send_json(403, {"error": "Unexpected request origin"})
                return
            try:
                if route.path == "/api/evidence":
                    self.handle_evidence_upload(route)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 8192:
                    raise ValueError("Invalid request size")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or not isinstance(payload.get("testId"), str):
                    raise ValueError("Invalid update payload")
                items = save_item(tracker, payload["testId"], payload)
                self.send_json(200, items)
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                self.send_json(400, {"error": str(error)})

        def handle_evidence_upload(self, route):
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_REQUEST_BYTES:
                raise ValueError("Evidence files must be 8 MB or smaller")
            content_type = self.headers.get("Content-Type", "")
            if not content_type.lower().startswith("multipart/form-data;"):
                raise ValueError("Upload must use multipart form data")

            try:
                content_type_bytes = content_type.encode("ascii")
            except UnicodeEncodeError as error:
                raise ValueError("Invalid multipart content type") from error
            message = BytesParser(policy=policy.default).parsebytes(
                b"MIME-Version: 1.0\r\nContent-Type: "
                + content_type_bytes
                + b"\r\n\r\n"
                + self.rfile.read(length)
            )
            if not message.is_multipart():
                raise ValueError("Invalid multipart upload")
            files = [
                part
                for part in message.iter_parts()
                if part.get_param("name", header="content-disposition") == "file"
                and part.get_filename()
            ]
            if len(files) != 1:
                raise ValueError("Upload exactly one evidence file")

            payload = files[0].get_payload(decode=True) or b""
            if len(payload) > MAX_UPLOAD_BYTES:
                raise ValueError("Evidence files must be 8 MB or smaller")
            test_id = parse_qs(route.query).get("testId", [""])[0]
            items = save_evidence(tracker, test_id, files[0].get_filename(), payload)
            self.send_json(200, items)

        def log_message(self, format_string, *args):
            print(f"{self.address_string()} - {format_string % args}")

    return Handler


def main() -> int:
    args = parse_args()
    if not 1024 <= args.port <= 65535:
        print("Port must be between 1024 and 65535", file=sys.stderr)
        return 2
    try:
        tracker = resolve_tracker(args.tenant_key)
        server = DashboardServer(
            ("127.0.0.1", args.port),
            make_handler(tracker, args.port),
        )
    except (OSError, ValueError) as error:
        print(f"Could not start dashboard: {error}", file=sys.stderr)
        return 1

    print(f"Editing: {tracker}")
    print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping remediation dashboard.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
