"""Local classroom server. Run from the folder containing workflows.py."""
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs
import csv
from io import StringIO
from product import TITLE, PROMPT, FIELDS, evaluate
from exporter import export_csv, export_filename, export_pdf

ROOT = Path(__file__).resolve().parent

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
    return evaluate(datasets), resolved

def render(values, export_error=None):
    inputs = []
    for key, label, hint, example in FIELDS:
        value = values.get(key, example)
        inputs.append(f'<label for="{key}">{escape(label)}</label><small>{escape(hint)}</small>'
                      f'<textarea id="{key}" name="{key}" rows="{min(6,max(2,example.count(chr(10))+1))}" required>{escape(value)}</textarea>')
    if export_error is not None:
        result = '<section role="alert"><h2>Check your input</h2><p>'+escape(export_error)+'</p></section>'
        return Template((ROOT/'index.html').read_text()).substitute(title=TITLE,prompt=PROMPT,fields=''.join(inputs),result=result)
    try:
        tables, resolved = _evaluate_values(values)
        result = ''
        for title, headers, rows in tables:
            result += '<section><h2>'+escape(title)+'</h2><div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(h)+'</th>' for h in headers)+'</tr></thead><tbody>'
            for row in rows:
                result += '<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>'
            result += '</tbody></table></div>'+('' if rows else '<p>No items to show.</p>')+'</section>'
        hidden = ''.join(f'<input type="hidden" name="{key}" value="{escape(resolved[key])}">' for key, _, _, _ in FIELDS)
        result += ('<form method="post">' + hidden
                   + '<button type="submit" formaction="/export/csv">Download CSV</button> '
                   + '<button type="submit" formaction="/export/pdf">Download PDF</button></form>')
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
                tables, _ = _evaluate_values(flat)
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
