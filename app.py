"""Local classroom server. Run from the folder containing workflows.py."""
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs
import csv
from io import StringIO
import json
from product import TITLE, PROMPT, FIELDS, evaluate
from exporter import export_csv, export_filename, export_pdf

ROOT = Path(__file__).resolve().parent

_COL_META = {
    'events': [('Payment ref', False), ('Event ID', False), ('Amount (paise)', True)],
    'settled': [('Line ID', False), ('Payment ref', False), ('Settled (paise)', True)],
    'refunds': [('Payment ref', False), ('Captured (paise)', True), ('Refund (paise)', True)],
}

_BADGE_CLASSES = {
    'matched': 'badge-ok',
    'captured': 'badge-ok',
    'partial': 'badge-info',
    'refunded': 'badge-info',
    'short': 'badge-warn',
    'excess': 'badge-bad',
    'missing': 'badge-bad',
    'invalid': 'badge-bad',
}

_PRESETS = {
    'short_dup': {
        'events': FIELDS[0][3],
        'settled': FIELDS[1][3],
        'refunds': FIELDS[2][3],
        'hint': 'Default case: A-01 is duplicated (ignored), and B is short-settled (900 vs 1000 paise). Click "Run check" to see B flagged as short.',
    },
    'clean': {
        'events': 'A,A-01,1000\nB,B-01,1000',
        'settled': 'S-01,A,500\nS-02,A,500\nS-03,B,1000',
        'refunds': 'A,1000,0\nB,1000,0',
        'hint': 'All payments settle in full with no refunds. Click "Run check" to verify 0 follow-up exceptions.',
    },
    'missing_excess': {
        'events': 'ORD-101,E-01,5000\nORD-101,E-02,-1000\nORD-102,E-03,3000',
        'settled': 'S-01,ORD-101,4500',
        'refunds': 'ORD-101,5000,1000\nORD-102,3000,0',
        'hint': 'ORD-101 has a 1000 paise refund but 4500 settled (excess by 500); ORD-102 has no settlement line (missing). Click "Run check" to compare.',
    },
    'blank': {
        'events': ',,',
        'settled': ',,',
        'refunds': ',,',
        'hint': 'Cleared to 1 empty row per table — enter your own payment, settlement, and refund data, then click "Run check".',
    },
}

_UI_SCRIPT = r"""<script>
(function(){
  var COL_META = __COL_META__;
  var PRESETS = __PRESETS__;

  function parseCsvLine(line) {
    var out = [], cur = '', inQ = false;
    for (var i = 0; i < line.length; i++) {
      var ch = line[i];
      if (inQ) {
        if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
        else if (ch === '"') { inQ = false; }
        else { cur += ch; }
      } else {
        if (ch === '"') { inQ = true; }
        else if (ch === ',') { out.push(cur); cur = ''; }
        else { cur += ch; }
      }
    }
    out.push(cur);
    return out;
  }

  function toCsvCell(v) {
    var s = String(v == null ? '' : v);
    if (/[",\n\r]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function parseRows(text, nCols) {
    var lines = (text || '').replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n');
    var rows = [];
    for (var i = 0; i < lines.length; i++) {
      if (!lines[i].trim()) continue;
      var cells = parseCsvLine(lines[i]);
      while (cells.length < nCols) cells.push('');
      rows.push(cells.slice(0, nCols));
    }
    if (!rows.length) {
      var empty = [];
      for (var c = 0; c < nCols; c++) empty.push('');
      rows.push(empty);
    }
    return rows;
  }

  function validateCell(key, colIdx, val, isNumeric) {
    var v = val.trim();
    if (!v) return 'Required';
    if (isNumeric) {
      var allowNeg = (key === 'events' && colIdx === 2);
      var ok = allowNeg ? /^-?[0-9]+$/.test(v) : /^[0-9]+$/.test(v);
      if (!ok) return 'Whole integer paise only';
    }
    return '';
  }

  var editors = {};

  document.querySelectorAll('.dataset-card').forEach(function(card) {
    var key = card.dataset.key;
    var meta = COL_META[key];
    var ta = card.querySelector('textarea');
    var wrap = card.querySelector('.editor-wrap');
    var errHint = card.querySelector('.row-error-hint');
    var toggleBtn = card.querySelector('.btn-raw-toggle');
    var clearBtn = card.querySelector('.btn-clear');
    var rawMode = false;

    function syncTextarea(rows) {
      var lines = [];
      for (var i = 0; i < rows.length; i++) {
        if (rows[i].some(function(c) { return c.trim() !== ''; })) {
          lines.push(rows[i].map(toCsvCell).join(','));
        }
      }
      ta.value = lines.join('\n');
    }

    function renderTable() {
      var rows = parseRows(ta.value, meta.length);
      wrap.innerHTML = '';
      var table = document.createElement('table');
      table.className = 'row-table';

      var thead = document.createElement('thead');
      var htr = document.createElement('tr');
      meta.forEach(function(col) {
        var th = document.createElement('th');
        th.textContent = col[0];
        if (col[1]) th.className = 'num';
        htr.appendChild(th);
      });
      var dth = document.createElement('th');
      dth.className = 'del-col';
      htr.appendChild(dth);
      thead.appendChild(htr);
      table.appendChild(thead);

      var tbody = document.createElement('tbody');

      function collectRows() {
        var out = [];
        var firstErr = '';
        tbody.querySelectorAll('tr').forEach(function(tr) {
          var rowVals = [];
          var rowHasAny = false;
          var inputs = tr.querySelectorAll('input');
          inputs.forEach(function(inp) {
            if (inp.value.trim() !== '') rowHasAny = true;
            rowVals.push(inp.value);
          });
          inputs.forEach(function(inp, ci) {
            var msg = rowHasAny ? validateCell(key, ci, inp.value, meta[ci][1]) : '';
            inp.classList.toggle('invalid', Boolean(msg));
            if (msg && !firstErr) firstErr = msg + ' (' + meta[ci][0] + ')';
          });
          out.push(rowVals);
        });
        errHint.textContent = firstErr;
        errHint.classList.toggle('visible', Boolean(firstErr));
        syncTextarea(out);
      }

      function addRowElement(vals, focusFirst) {
        var tr = document.createElement('tr');
        meta.forEach(function(col, ci) {
          var td = document.createElement('td');
          var inp = document.createElement('input');
          inp.type = 'text';
          inp.value = vals[ci] || '';
          inp.placeholder = col[0];
          if (col[1]) {
            inp.className = 'num';
            inp.inputMode = 'numeric';
          }
          inp.addEventListener('input', collectRows);
          inp.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && ci === meta.length - 1 && tr === tbody.lastElementChild) {
              e.preventDefault();
              if (tbody.children.length < 200) {
                addRowElement([], true);
                collectRows();
              }
            }
          });
          td.appendChild(inp);
          tr.appendChild(td);
        });
        var dtd = document.createElement('td');
        dtd.className = 'del-col';
        var del = document.createElement('button');
        del.type = 'button';
        del.className = 'btn-del';
        del.title = 'Remove row';
        del.textContent = '\u00d7';
        del.addEventListener('click', function() {
          if (tbody.children.length > 1) {
            tr.remove();
          } else {
            tr.querySelectorAll('input').forEach(function(i) { i.value = ''; });
          }
          collectRows();
          addBtn.disabled = tbody.children.length >= 200;
        });
        dtd.appendChild(del);
        tr.appendChild(dtd);
        tbody.appendChild(tr);
        if (focusFirst) {
          var first = tr.querySelector('input');
          if (first) first.focus();
        }
      }

      rows.forEach(function(r) { addRowElement(r, false); });
      table.appendChild(tbody);
      wrap.appendChild(table);

      var addBtn = document.createElement('button');
      addBtn.type = 'button';
      addBtn.className = 'btn-sm btn-ghost';
      addBtn.textContent = '+ Add row';
      addBtn.disabled = tbody.children.length >= 200;
      addBtn.addEventListener('click', function() {
        if (tbody.children.length < 200) {
          addRowElement([], true);
          collectRows();
          addBtn.disabled = tbody.children.length >= 200;
        }
      });
      wrap.appendChild(addBtn);
      collectRows();
    }

    ta.classList.add('is-hidden');
    ta.removeAttribute('required');
    renderTable();

    toggleBtn.addEventListener('click', function() {
      rawMode = !rawMode;
      if (rawMode) {
        wrap.classList.add('is-hidden');
        ta.classList.remove('is-hidden');
        toggleBtn.textContent = 'Table editor';
        errHint.classList.remove('visible');
      } else {
        ta.classList.add('is-hidden');
        wrap.classList.remove('is-hidden');
        toggleBtn.textContent = 'Raw CSV';
        renderTable();
      }
    });

    ta.addEventListener('paste', function(e) {
      var clip = (e.clipboardData || window.clipboardData);
      if (!clip) return;
      var txt = clip.getData('text');
      if (txt && txt.indexOf('\t') !== -1 && txt.indexOf(',') === -1) {
        e.preventDefault();
        var converted = txt.replace(/\t/g, ',');
        var start = ta.selectionStart, end = ta.selectionEnd;
        ta.value = ta.value.slice(0, start) + converted + ta.value.slice(end);
        ta.selectionStart = ta.selectionEnd = start + converted.length;
        ta.dispatchEvent(new Event('input'));
      }
    });

    clearBtn.addEventListener('click', function() {
      ta.value = '';
      if (!rawMode) renderTable();
    });

    editors[key] = {
      setValue: function(v) {
        ta.value = v;
        if (!rawMode) renderTable();
      }
    };
  });

  var presetHint = document.getElementById('preset-hint');
  document.querySelectorAll('.preset-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var p = PRESETS[btn.dataset.preset];
      if (!p) return;
      ['events', 'settled', 'refunds'].forEach(function(k) {
        if (editors[k]) editors[k].setValue(p[k]);
      });
      document.querySelectorAll('.preset-btn').forEach(function(b) {
        b.classList.toggle('active', b === btn);
      });
      if (presetHint && p.hint) presetHint.textContent = p.hint;
      if (btn.dataset.preset === 'blank') {
        var resultsEl = document.querySelector('article[aria-label="Results"]');
        if (resultsEl) {
          resultsEl.querySelectorAll('.kpi-val').forEach(function(el) { el.textContent = '0'; });
          var kpiCards = resultsEl.querySelectorAll('.kpi-card');
          if (kpiCards[2]) { kpiCards[2].classList.remove('warn'); kpiCards[2].classList.add('ok'); }
          resultsEl.querySelectorAll('section').forEach(function(sec) {
            var tbody = sec.querySelector('tbody');
            if (tbody) tbody.innerHTML = '';
            if (sec.querySelector('table') && !sec.querySelector('.empty-msg')) {
              var p = document.createElement('p');
              p.className = 'empty-msg';
              p.textContent = 'No items to show.';
              sec.appendChild(p);
            }
          });
        }
      }
    });
  });

})();
</script>"""


def _evaluate_values(values):
    datasets = {}
    resolved = {}
    for key, label, _, example in FIELDS:
        raw = values.get(key, example)
        resolved[key] = raw
        rows = list(csv.reader(StringIO(raw.strip()), strict=True))
        if not rows or len(rows)>200 or any(not row or any(not v.strip() for v in row) for row in rows):
            raise ValueError(f'{label}: enter 1 to 200 complete rows.')
        datasets[key] = rows
    return evaluate(datasets), resolved, datasets


def _id_summary(datasets):
    """Map normalized payment reference to displayable event IDs and settlement line IDs."""
    event_ids = {}
    seen_eids = set()
    dup_counts = {}
    for row in datasets.get('events', []):
        ref, eid = row[0].strip().replace('-', '').upper(), row[1].strip()
        if eid in seen_eids:
            dup_counts[ref] = dup_counts.get(ref, 0) + 1
            continue
        seen_eids.add(eid)
        event_ids.setdefault(ref, []).append(eid)

    line_ids = {}
    for row in datasets.get('settled', []):
        lid, ref = row[0].strip(), row[1].strip().replace('-', '').upper()
        line_ids.setdefault(ref, []).append(lid)

    return event_ids, dup_counts, line_ids


def _render_cell(header, value):
    text = str(value)
    low_h = header.lower()
    if low_h in ('result', 'refund state'):
        cls = _BADGE_CLASSES.get(text.lower(), 'badge-info')
        return f'<td><span class="badge {cls}">{escape(text)}</span></td>'
    if '(paise)' in low_h:
        return f'<td class="num">{escape(text)}</td>'
    return f'<td>{escape(text)}</td>'


def render(values, export_error=None):
    inputs = [
        '<div class="preset-bar"><div class="preset-row"><span class="preset-label">Sample scenarios:</span>'
        '<button type="button" class="btn-sm btn-ghost preset-btn" data-preset="short_dup">Short payout + duplicate</button>'
        '<button type="button" class="btn-sm btn-ghost preset-btn" data-preset="clean">Clean match</button>'
        '<button type="button" class="btn-sm btn-ghost preset-btn" data-preset="missing_excess">Missing &amp; excess</button>'
        '<button type="button" class="btn-sm btn-ghost preset-btn" data-preset="blank">Start blank</button>'
        '</div><p class="preset-hint" id="preset-hint">Pick a scenario to load test data and see what changes after clicking "Run check".</p></div>'
    ]
    for key, label, hint, example in FIELDS:
        value = values.get(key, example)
        inputs.append(
            f'<div class="dataset-card" data-key="{key}">'
            f'<div class="dataset-head"><div class="dataset-title">'
            f'<label for="{key}">{escape(label)}</label></div>'
            f'<div class="dataset-tools">'
            f'<button type="button" class="btn-sm btn-ghost btn-raw-toggle">Raw CSV</button>'
            f'<button type="button" class="btn-sm btn-ghost btn-clear">Clear</button>'
            f'</div></div>'
            f'<small>{escape(hint)}</small>'
            f'<div class="editor-wrap"></div>'
            f'<p class="row-error-hint"></p>'
            f'<textarea id="{key}" name="{key}" rows="{min(6,max(2,example.count(chr(10))+1))}" required>{escape(value)}</textarea>'
            f'</div>'
        )
    script = _UI_SCRIPT.replace('__COL_META__', json.dumps(_COL_META)).replace('__PRESETS__', json.dumps(_PRESETS))
    inputs.append(script)

    if export_error is not None:
        result = '<section role="alert"><h2>Check your input</h2><p>'+escape(export_error)+'</p></section>'
        return Template((ROOT/'index.html').read_text()).substitute(title=TITLE,prompt=PROMPT,fields=''.join(inputs),result=result)
    try:
        tables, resolved, datasets = _evaluate_values(values)
        event_ids_map, dup_counts, line_ids_map = _id_summary(datasets)
        hidden = ''.join(f'<input type="hidden" name="{key}" value="{escape(resolved[key])}">' for key, _, _, _ in FIELDS)
        result = (
            '<div class="results-bar"><h2>Results</h2>'
            '<form method="post" class="export-actions">' + hidden
            + '<button type="submit" class="btn-sm btn-ghost" formaction="/export/csv">Download CSV</button>'
            + '<button type="submit" class="btn-sm btn-ghost" formaction="/export/pdf">Download PDF</button>'
            + '</form></div>'
        )

        # KPI summary strip from All payments (tables[1])
        all_rows = tables[1][2] if len(tables) > 1 else []
        total_checked = len(all_rows)
        matched_count = sum(1 for r in all_rows if len(r) > 4 and str(r[4]).lower() == 'matched')
        followup_count = total_checked - matched_count
        kpi_warn = ' warn' if followup_count > 0 else ' ok'
        result += (
            '<div class="kpi-strip">'
            f'<div class="kpi-card"><div class="kpi-label">Payments checked</div><div class="kpi-val">{total_checked}</div></div>'
            f'<div class="kpi-card ok"><div class="kpi-label">Matched</div><div class="kpi-val">{matched_count}</div></div>'
            f'<div class="kpi-card{kpi_warn}"><div class="kpi-label">Needs follow-up</div><div class="kpi-val">{followup_count}</div></div>'
            '</div>'
        )

        for idx, (title, headers, rows) in enumerate(tables):
            is_all = (idx == 1)
            head_html = f'<h2>{escape(title)}</h2>'
            display_headers = (
                [headers[0], 'Event IDs', 'Line IDs', *headers[1:]] if is_all else list(headers)
            )
            ths = ''.join(
                f'<th class="num">{escape(h)}</th>' if '(paise)' in h.lower() else f'<th>{escape(h)}</th>'
                for h in display_headers
            )
            body_rows = []
            for row in rows:
                if is_all:
                    ref_key = str(row[0]).strip().replace('-', '').upper()
                    eids = ', '.join(event_ids_map.get(ref_key, [])) or '—'
                    dups = dup_counts.get(ref_key, 0)
                    if dups:
                        eids += f' ({dups} dup ignored)'
                    lids = ', '.join(line_ids_map.get(ref_key, [])) or '—'
                    cells_html = (
                        _render_cell(headers[0], row[0])
                        + f'<td class="ids">{escape(eids)}</td>'
                        + f'<td class="ids">{escape(lids)}</td>'
                        + ''.join(_render_cell(h, v) for h, v in zip(headers[1:], row[1:]))
                    )
                else:
                    cells_html = ''.join(_render_cell(h, v) for h, v in zip(headers, row))
                body_rows.append(f'<tr>{cells_html}</tr>')
            result += (
                f'<section>{head_html}<div class="scroll"><table><thead><tr>{ths}</tr></thead>'
                f'<tbody>{"".join(body_rows)}</tbody></table></div>'
                + ('' if rows else '<p>No items to show.</p>')
                + '</section>'
            )
    except (ValueError, csv.Error) as e:
        result = '<section role="alert"><h2>Check your input</h2><p>'+escape(str(e))+'</p></section>'
    return Template((ROOT/'index.html').read_text()).substitute(title=TITLE,prompt=PROMPT,fields=''.join(inputs),result=result)

class Handler(BaseHTTPRequestHandler):
    def respond(self, data, content_type, headers=None):
        self.send_response(200)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path=='/style.css':
            self.respond((ROOT/'style.css').read_bytes(),'text/css')
        elif self.path=='/':
            self.respond(render({}).encode(),'text/html; charset=utf-8')
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path not in ('/', '/export/csv', '/export/pdf'):
            return self.send_error(404)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0 <= size <= 64000:
                return self.send_error(413)
            values=parse_qs(self.rfile.read(size).decode(),keep_blank_values=True)
        except (ValueError,UnicodeError):
            return self.send_error(400)
        flat={key:v[0] for key,v in values.items()}
        if self.path in ('/export/csv', '/export/pdf'):
            try:
                tables, _, _ = _evaluate_values(flat)
                if self.path=='/export/csv':
                    data=export_csv(tables)
                    ctype='text/csv; charset=utf-8'
                    fname=export_filename('csv')
                else:
                    data=export_pdf(tables)
                    ctype='application/pdf'
                    fname=export_filename('pdf')
                return self.respond(data, ctype, {'Content-Disposition': f'attachment; filename="{fname}"'})
            except (ValueError, csv.Error) as e:
                return self.respond(render(flat, export_error=str(e)).encode(),'text/html; charset=utf-8')
        self.respond(render(flat).encode(),'text/html; charset=utf-8')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    port=parser.parse_args().port
    server=HTTPServer(('127.0.0.1',port),Handler)
    print(f'{TITLE} is running at http://127.0.0.1:{port}. Press Ctrl+C to stop.',flush=True)
    server.serve_forever()
