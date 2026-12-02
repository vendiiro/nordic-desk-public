"""Import page: bring your own Nordnet files and get a desk built from them.

Static shell; importpage.js posts the files to /api/import and only draws what the server returns.
Works without any holdings on disk, so it carries its own small footer.
"""
from __future__ import annotations

from pathlib import Path

from .core import masthead, page
from .huurre import CSS as DESK_CSS

SCRIPT = Path(__file__).with_name("importpage.js")

CSS = DESK_CSS + """
.imp { display: grid; gap: var(--space-lg); padding-block: var(--space-lg) var(--space-2xl); }
.imp h1 { font-size: var(--text-3xl); } .imp p { max-width: 62ch; color: var(--color-ink-2); margin: 0; }
.imp-step { display: grid; grid-template-columns: 36px minmax(0, 1fr); gap: var(--space-md); }
.imp-n { width: 28px; height: 28px; border: var(--rule-hair) solid var(--color-ink-2); border-radius: 50%; display: grid; place-items: center; font: var(--text-sm) var(--font-num); }
.imp-card { border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-lg); display: grid; gap: var(--space-md); min-width: 0; }
.imp-card[hidden] { display: none; }
.imp-drop { border: 1.5px dashed var(--color-rule-2); border-radius: var(--radius-card); padding: var(--space-xl) var(--space-lg); text-align: center; background: var(--color-paper-2); display: grid; gap: var(--space-sm); justify-items: center; }
.imp-drop.over { border-color: var(--color-accent); background: var(--color-sel); }
.imp-drop b { font-size: var(--text-lg); font-weight: 500; }
.imp-btn { min-height: 40px; padding: 0 var(--space-md); border-radius: var(--radius-pill); border: var(--rule-hair) solid var(--color-accent); background: var(--color-accent); color: var(--color-accent-ink); font: inherit; font-weight: 500; cursor: pointer; }
.imp-btn.sec { background: var(--color-paper); color: var(--color-accent); border-color: var(--color-rule-2); }
.imp-btn:disabled { opacity: .55; cursor: not-allowed; }
.imp-files { list-style: none; margin: 0; padding: 0; }
.imp-files li { display: flex; justify-content: space-between; gap: var(--space-sm); padding: var(--space-xs) 0; border-top: var(--rule-hair) solid var(--color-rule); }
.imp-facts { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-md); }
.imp-facts div { border-top: 2px solid var(--color-ink); padding-top: var(--space-xs); display: grid; }
.imp-facts b { font: 400 var(--text-xl) var(--font-num); font-weight: 400; }
.imp select, .imp input[type=text] { min-height: 36px; font: inherit; border: var(--rule-hair) solid var(--color-rule-2); border-radius: var(--radius-pill); padding: 0 var(--space-xs); background: var(--color-paper); max-width: 100%; }
.imp label { font-size: var(--text-sm); font-weight: 500; display: grid; gap: 2px; justify-items: start; }
.imp-msg { font-size: var(--text-sm); } .imp-msg.err { color: var(--color-down); } .imp-msg.ok { color: var(--color-up); }
.imp-row { display: flex; gap: var(--space-sm); flex-wrap: wrap; align-items: end; }
@media (max-width: 60rem) { .imp h1 { font-size: var(--text-2xl); } .imp-facts { grid-template-columns: repeat(2, minmax(0, 1fr)); } .imp-card { padding: var(--space-md); } }
"""


def import_page() -> str:
    body = f"""{masthead("Import")}
<main class="container imp" id="imp">
<div><h1>Bring your own holdings</h1>
<p>Load a Nordnet portfolio report (PDF) and, if you like, the daily-development export (CSV). The desk builds your own dashboard, ideas and forecasts from them.</p></div>
<div class="imp-step"><span class="imp-n" aria-hidden="true">1</span><section class="imp-card" aria-labelledby="s1"><h2 id="s1">Add your files</h2>
<div class="imp-drop" id="drop"><b>Drop a Nordnet PDF or CSV here</b><span class="note">or</span>
<button type="button" class="imp-btn" id="pick">Choose files</button><input type="file" id="file" accept=".pdf,.csv,.txt" multiple hidden></div>
<ul class="imp-files" id="files"></ul><p class="imp-msg" id="msg" role="status"></p></section></div>
<div class="imp-step" id="s2" hidden><span class="imp-n" aria-hidden="true">2</span><section class="imp-card" aria-labelledby="s2h"><h2 id="s2h">Check what we read</h2>
<div class="imp-facts" id="tiles"></div><p class="note" id="s2note"></p>
<div class="table-wrap"><table><thead><tr><th>Name in file</th><th>Ticker</th><th class="r">Qty</th><th class="r">Value €</th></tr></thead><tbody id="rows"></tbody></table></div></section></div>
<div class="imp-step" id="s3" hidden><span class="imp-n" aria-hidden="true">3</span><section class="imp-card" aria-labelledby="s3h"><h2 id="s3h">Build your desk</h2>
<p class="note">You get your own profile. Your files stay on this computer; only tickers go to outside services, never amounts.</p>
<div class="imp-row"><label>Profile name<input type="text" id="profile" value="my-portfolio" maxlength="64" pattern="[A-Za-z0-9][A-Za-z0-9._-]*"></label>
<button type="button" class="imp-btn" id="save">Save my holdings</button><button type="button" class="imp-btn sec" id="reset">Start over</button></div>
<p class="imp-msg" id="msg3" role="status"></p></section></div>
</main>
<footer class="foot"><div class="container"><p>Files are read by the local desk server and are not stored; only the holdings you confirm are saved, in your own git-ignored profile folder. Not investment advice.</p></div></footer>"""
    return page("Import", "Bring your own Nordnet holdings and build your own desk.", "huurre", "P3 H3 E3 S3 R3 V3", CSS, body,
                f"<script>{SCRIPT.read_text(encoding='utf-8')}</script>")
