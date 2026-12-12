"""
Web interface of a node: what its actor can do and see.

The rights of section 2 are enforced by cryptography, not only by the page:
the node holds only its own actor's private key, so it can decrypt a grade only
if the grade was encrypted for that actor.
"""
import html
import time

from cryptography.fernet import InvalidToken

from blockchain import chain_report
from config import ACTORS, COURSES, DIFFICULTY, actors_with_role, name_of
from crypto_utils import open_envelope

RIGHTS = {
    "teacher":   ("Yes: publishes grades", "All the grades they published"),
    "student":   ("No", "Only their own grades"),
    "registrar": ("No", "All the grades"),
    "dean":      ("No", "The list of published grades (student, course), not the values"),
}


def e(text):
    return html.escape(str(text))


def when(ts, with_date=True):
    return time.strftime("%Y-%m-%d %H:%M:%S" if with_date else "%H:%M:%S", time.localtime(ts))


def read_value(node, tx):
    """(readable, text): what this node's actor gets when it tries to decrypt the grade."""
    try:
        return True, open_envelope(tx["envelope"], node.actor, node.private_key)
    except PermissionError:
        return False, "not authorized: not encrypted for " + name_of(node.actor)
    except (ValueError, InvalidToken, KeyError, TypeError):
        return False, "decryption failed: the encrypted data was modified"


def grade_cell(node, tx):
    readable, text = read_value(node, tx)
    if readable:
        return f'<span class="grade">{e(text)}</span>'
    return f'<span class="locked">&#128274; {e(text)}</span>'


def cipher(tx):
    return f'<code class="cipher">{e(tx["envelope"]["data"][:28])}&hellip;</code>'


def grade_table(node, records, empty):
    if not records:
        return f'<p class="muted">{e(empty)}</p>'
    rows = "".join(
        f"<tr><td>{block.index}</td><td>{when(tx['timestamp'])}</td><td>{e(name_of(tx['student']))}</td>"
        f"<td>{e(tx['course'])}</td><td>{grade_cell(node, tx)}</td><td>{cipher(tx)}</td></tr>"
        for block, tx in records)
    return ("<table><tr><th>Block</th><th>Published</th><th>Student</th><th>Course</th><th>Grade</th>"
            f"<th>Stored on the blockchain (encrypted)</th></tr>{rows}</table>")


def role_section(node, grades):
    actor, role = node.actor, node.role
    if role == "teacher":
        students = "".join(f'<option value="{s}">{e(name_of(s))}</option>' for s in actors_with_role("student"))
        courses = "".join(f"<option>{e(c)}</option>" for c in COURSES)
        mine = [(b, t) for b, t in grades if t["author"] == actor]
        return f"""
<section class="card"><h2>Publish a grade</h2>
<form method="post" action="/ui/publish" class="row">
  <label>Student<select name="student">{students}</select></label>
  <label>Course<select name="course">{courses}</select></label>
  <label>Grade /20<input name="grade" type="number" min="0" max="20" step="0.25" required></label>
  <button>Publish</button>
</form>
<p class="muted">The grade is encrypted for the student, the registrar and you, signed with your private key,
then sent to every node. A student can only have one grade per course.</p></section>
<section class="card"><h2>Grades I published</h2>{grade_table(node, mine, "No grade published yet.")}</section>"""
    if role == "student":
        mine = [(b, t) for b, t in grades if t["student"] == actor]
        return f"""
<section class="card"><h2>My grades</h2>{grade_table(node, mine, "No grade published for you yet.")}</section>"""
    if role == "registrar":
        return f"""<section class="card"><h2>All the grades</h2>
{grade_table(node, grades, "No grade published yet.")}</section>"""
    return f"""<section class="card"><h2>Published grades</h2>
<p class="muted">The dean sees which student received a grade in which course, but not its value.</p>
{grade_table(node, grades, "No grade published yet.")}</section>"""


def hidden_from(node, tx):
    """A student does not see anything about the grades of other students."""
    return node.role == "student" and tx.get("student") != node.actor


def describe(node, tx):
    if hidden_from(node, tx):
        return f'<span class="locked">&#128274; encrypted record (not for me)</span> &middot; {cipher(tx)}'
    return (f"{e(name_of(tx.get('author')))} &rarr; {e(name_of(tx.get('student')))} &middot; {e(tx.get('course'))} "
            f"&middot; {cipher(tx)} &middot; signed")


def explorer(node, blocks, report):
    rows = []
    for block, reason in zip(blocks, report):
        content = ("<br>".join(describe(node, t) for t in block.transactions)
                   or '<span class="muted">genesis</span>')
        status = (f'<span class="ok">&#10004; valid</span>' if reason is None
                  else f'<span class="bad">&#10008; {e(reason)}</span>')
        rows.append(
            f'<tr class="{"" if reason is None else "badrow"}"><td>{block.index}</td>'
            f"<td>{when(block.timestamp) if block.index else '-'}</td><td>{e(name_of(block.miner))}</td>"
            f"<td>{block.nonce}</td><td><code>{block.hash[:18]}&hellip;</code></td>"
            f"<td><code>{block.previous_hash[:18]}&hellip;</code></td><td>{content}</td><td>{status}</td></tr>")
    return ("<table><tr><th>#</th><th>Mined</th><th>Miner</th><th>Nonce</th><th>Hash</th><th>Previous hash</th>"
            f"<th>Content</th><th>Integrity check</th></tr>{''.join(rows)}</table>")


def tests_section(node, grades):
    options = "".join(
        f'<option value="{t["id"]}">block {b.index} &middot; '
        + ("encrypted record" if hidden_from(node, t) else f'{e(name_of(t["student"]))} &middot; {e(t["course"])}')
        + "</option>" for b, t in grades)
    tamper = (f"""
<form method="post" action="/ui/tamper" class="row">
  <label>Grade record<select name="tx">{options}</select></label>
  <label>Field<select name="field"><option value="grade">grade value</option>
    <option value="student">student</option><option value="course">course</option></select></label>
  <label>New value<input name="value" required placeholder="20/20"></label>
  <label class="check"><input type="checkbox" name="remine"> recompute the proof of work</label>
  <button class="danger">Modify my copy</button>
</form>""" if grades else '<p class="muted">No grade in the blockchain yet.</p>')
    forge = ""
    if node.role != "teacher":
        students = "".join(f'<option value="{s}">{e(name_of(s))}</option>' for s in actors_with_role("student"))
        courses = "".join(f"<option>{e(c)}</option>" for c in COURSES)
        forge = f"""
<h3>Integrity: publish a grade without being the teacher</h3>
<form method="post" action="/ui/forge" class="row">
  <label>Author<select name="claim"><option value="teacher">claim to be the Teacher</option>
    <option value="self">sign as {e(name_of(node.actor))}</option></select></label>
  <label>Student<select name="student">{students}</select></label>
  <label>Course<select name="course">{courses}</select></label>
  <label>Grade /20<input name="grade" type="number" min="0" max="20" value="20"></label>
  <button class="danger">Send to the network</button>
</form>"""
    return f"""
<details class="card" id="tests"><summary>Security tests (integrity and availability)</summary>
<h3>Integrity: modify a grade directly in the blockchain of this node</h3>
{tamper}
<div class="row">
  <form method="post" action="/ui/propose"><button>Send my copy to the other nodes</button></form>
  <form method="post" action="/ui/sync"><button>Repair: download the valid chain of the network</button></form>
</div>
{forge}
<h3>Availability</h3>
<p class="muted">Stop this node by closing its console window (or Ctrl+C). The other nodes keep working.
Restart it with <code>python node.py --actor {e(node.actor)}</code>: it loads its saved copy, then downloads
the blocks it missed (longest valid chain).</p>
</details>"""


def render(node):
    with node.lock:
        blocks = list(node.blockchain.chain)
        pending = list(node.blockchain.pending)
        events = list(node.events)[:14]
        peers = dict(node.peer_online)
        message, node.message = node.message, None
        version = node.version
        mining = node.mining
    report = chain_report(blocks, DIFFICULTY)
    invalid = next((f"block {i}: {r}" for i, r in enumerate(report) if r), None)
    grades = [(b, t) for b in blocks for t in b.transactions if isinstance(t, dict) and "envelope" in t]
    can_write, can_read = RIGHTS[node.role]
    info = ACTORS[node.actor]

    if invalid:
        status = f'<div class="banner bad">&#9888; INTEGRITY ALERT: my copy of the blockchain is invalid &mdash; {e(invalid)}</div>'
    else:
        status = (f'<div class="banner ok">&#10004; Blockchain valid: {len(blocks)} blocks, every hash, proof of '
                  f'work and signature verified</div>')
    flash = ""
    if message:
        kind, text = message
        flash = f'<div class="flash {e(kind)}">{"<br>".join(e(line) for line in text.splitlines())}</div>'
    peer_chips = "".join(
        f'<span class="chip {"on" if up else "off" if up is False else ""}">{e(name_of(p))} '
        f'{"online" if up else "OFFLINE" if up is False else "..."}</span>' for p, up in peers.items())
    event_items = "".join(
        f'<li class="{e(kind)}"><span class="t">{when(ts, False)}</span> {e(text)}</li>'
        for ts, kind, text in events)
    pending_text = (f"{len(pending)} grade(s) waiting for a block" + (" &middot; mining..." if mining else "")
                    if pending else "none")
    # the blocks themselves are shown only to the teacher and the registrar
    chain_section = ("" if node.role in ("student", "dean") else
                     f'<section class="card"><h2>My copy of the blockchain</h2>{explorer(node, blocks, report)}</section>')

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{e(info['name'])} - Grades DApp</title><style>{CSS}</style></head><body>
<header>
  <div><div class="role {e(node.role)}">{e(node.role)}</div>
    <h1>{e(info['name'])}</h1>
    <div class="muted">Node of {e(info['name'])} &middot; {e(node.address)} &middot; proof of work difficulty {DIFFICULTY}</div></div>
</header>
{status}{flash}
<div class="grid">
  <main>{role_section(node, grades)}</main>
  <aside>
    <section class="card"><h2>My rights</h2>
      <p><b>Can write:</b> {e(can_write)}<br><b>Can consult:</b> {e(can_read)}</p></section>
    <section class="card"><h2>Network</h2><div>{peer_chips}</div>
      <p class="muted">Pending: {pending_text}</p></section>
    <section class="card"><h2>Node activity</h2><ul class="events">{event_items}</ul></section>
  </aside>
</div>
{chain_section}
{tests_section(node, grades)}
<script>
const VERSION = {version};
const tests = document.getElementById('tests');
tests.open = localStorage.getItem('tests-open') === '1';
tests.addEventListener('toggle', () => localStorage.setItem('tests-open', tests.open ? '1' : '0'));
setInterval(async () => {{
  const active = document.activeElement;
  if (active && ['INPUT', 'SELECT', 'TEXTAREA'].includes(active.tagName)) return;
  try {{
    const status = await (await fetch('/status')).json();
    if (status.version !== VERSION) location.reload();
  }} catch (error) {{}}
}}, 1500);
</script></body></html>"""


CSS = """
* { box-sizing: border-box; }
body { font-family: "Segoe UI", system-ui, sans-serif; margin: 0; padding: 20px 28px; background: #f4f6fb; color: #1e293b; font-size: 14px; }
header { display: flex; justify-content: space-between; align-items: center; background: #1e3a8a; color: #fff;
         padding: 16px 24px; border-radius: 10px; }
header h1 { margin: 4px 0; font-size: 26px; }
header .muted { color: #c7d2fe; }
.role { display: inline-block; text-transform: uppercase; font-size: 11px; letter-spacing: 1px; font-weight: 700;
        padding: 2px 10px; border-radius: 10px; background: #fbbf24; color: #1e293b; }
.role.student { background: #34d399; } .role.registrar { background: #60a5fa; } .role.dean { background: #f472b6; }
.banner { margin: 14px 0 0; padding: 10px 16px; border-radius: 8px; font-weight: 600; }
.banner.ok { background: #dcfce7; color: #166534; } .banner.bad { background: #fee2e2; color: #991b1b; border: 2px solid #dc2626; }
.flash { margin: 10px 0 0; padding: 10px 16px; border-radius: 8px; background: #e0e7ff; color: #1e3a8a; }
.flash.ok { background: #dcfce7; color: #166534; } .flash.error, .flash.warn { background: #fef3c7; color: #92400e; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 16px; margin-top: 14px; }
.card { background: #fff; border-radius: 10px; padding: 14px 18px; margin-bottom: 16px; box-shadow: 0 1px 3px #0f172a1a; }
.card h2 { font-size: 16px; margin: 0 0 10px; color: #1e3a8a; } h3 { font-size: 14px; margin: 16px 0 6px; }
summary { font-size: 16px; font-weight: 600; color: #1e3a8a; cursor: pointer; }
table { border-collapse: collapse; width: 100%; } th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
th { background: #f1f5f9; font-size: 12px; color: #475569; }
code { font-family: Consolas, monospace; font-size: 12px; } .cipher { color: #64748b; }
.grade { font-weight: 700; color: #15803d; font-size: 15px; } .locked { color: #b45309; font-weight: 600; }
.ok { color: #15803d; font-weight: 600; } .bad { color: #b91c1c; font-weight: 600; } .badrow td { background: #fef2f2; }
.muted { color: #64748b; } .row { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; margin: 6px 0; }
label { display: flex; flex-direction: column; font-size: 12px; color: #475569; gap: 3px; }
label.check { flex-direction: row; align-items: center; }
input, select { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; }
button { padding: 7px 14px; border: 0; border-radius: 6px; background: #1d4ed8; color: #fff; font-weight: 600; cursor: pointer; }
button.danger { background: #b91c1c; }
.chip { display: inline-block; margin: 2px 4px 2px 0; padding: 3px 10px; border-radius: 12px; background: #e2e8f0; font-size: 12px; }
.chip.on { background: #dcfce7; color: #166534; } .chip.off { background: #fee2e2; color: #991b1b; font-weight: 700; }
.events { list-style: none; padding: 0; margin: 0; font-size: 12px; } .events li { padding: 3px 0; border-bottom: 1px dashed #e2e8f0; }
.events .t { color: #64748b; font-family: Consolas, monospace; } .events .alert { color: #b91c1c; } .events .warn { color: #b45309; }
.events .ok { color: #166534; font-weight: normal; }
"""
