"""Local-only HTTP application and reproducible CLI."""
import argparse,json,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from engine import demo,run,TITLE
ROOT=Path(__file__).resolve().parent
MAX_BODY=4*1024*1024
def strict_json(raw):
    def bad(value):raise ValueError(f'Invalid JSON constant: {value}')
    return json.loads(raw,parse_constant=bad)
def encode(obj):return json.dumps(obj,allow_nan=False,ensure_ascii=False,indent=2).encode()
class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,mime='application/json; charset=utf-8'):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(body)
    def do_GET(self):
        route=urlsplit(self.path).path
        if route=='/api/demo':self.send(200,encode(demo()));return
        if route=='/api/health':self.send(200,encode({'status':'ok','project':TITLE}));return
        files={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript'),'/config.json':('config.json','application/json')}
        if route not in files:self.send(404,encode({'error':'Not found'}));return
        name,mime=files[route];self.send(200,(ROOT/'static'/name).read_bytes(),mime+'; charset=utf-8')
    def do_POST(self):
        if urlsplit(self.path).path!='/api/run':self.send(404,encode({'error':'Not found'}));return
        if self.headers.get_content_type()!='application/json':self.send(415,encode({'error':'Expected application/json'}));return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=MAX_BODY:self.send(413,encode({'error':'Request must be 1 byte–4 MiB'}));return
            case=strict_json(self.rfile.read(length));result=run(case);body=encode(result)
        except (ValueError,TypeError,KeyError,OverflowError,UnicodeError) as exc:self.send(400,encode({'error':str(exc)}));return
        except Exception as exc:
            print(f'Execution error: {type(exc).__name__}',file=sys.stderr)
            self.send(500,encode({'error':'Execution failed; inspect local server console.'}));return
        self.send(200,body)
def server(host='127.0.0.1',port=8000):return ThreadingHTTPServer((host,port),Handler)
def main():
    p=argparse.ArgumentParser(description=TITLE);p.add_argument('--serve',action='store_true');p.add_argument('--port',type=int,default=8000);p.add_argument('--input',type=Path);p.add_argument('--output',type=Path);p.add_argument('--write-demo',type=Path);a=p.parse_args()
    if a.serve:
        with server(port=a.port) as s:
            print(f'{TITLE}: http://127.0.0.1:{a.port}',flush=True)
            try:s.serve_forever()
            except KeyboardInterrupt:pass
        return
    try:
        case=strict_json(a.input.read_bytes()) if a.input else demo()
        if a.write_demo:a.write_demo.write_bytes(encode(demo()))
        result=encode(run(case))
        if a.output:a.output.write_bytes(result)
        else:print(result.decode())
    except (ValueError,TypeError,KeyError,OSError) as exc:p.exit(2,f'Error: {exc}\n')
if __name__=='__main__':main()
