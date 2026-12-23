import json,threading,unittest,urllib.request,urllib.error
from app import server
from engine import demo
class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=server(port=0);cls.url=f'http://127.0.0.1:{cls.s.server_port}';cls.t=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.t.start()
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.t.join()
    def request(self,path,body=None,content='application/json'):
        req=urllib.request.Request(self.url+path,data=body,headers={'Content-Type':content})
        try:
            with urllib.request.urlopen(req,timeout=60) as r:return r.status,r.read(),r.headers
        except urllib.error.HTTPError as e:return e.code,e.read(),e.headers
    def test_static_and_security(self):
        for uri in ['/','/style.css','/app.js','/config.json','/api/demo','/api/health']:
            status,body,headers=self.request(uri);self.assertEqual(status,200);self.assertTrue(body);self.assertIn('script-src',headers['Content-Security-Policy'])
        self.assertEqual(self.request('/../../engine.py')[0],404)
    def test_demo_run(self):
        c=json.loads(self.request('/api/demo')[1]);self.assertEqual(c,demo())
        status,body,_=self.request('/api/run',json.dumps(c).encode());self.assertEqual(status,200,body)
        r=json.loads(body);self.assertTrue(r['metrics']);self.assertTrue(r['tables']);self.assertTrue(r['trace']);self.assertEqual(len(r['chart']['labels']),len(r['chart']['values']))
    def test_bad_requests(self):
        for payload in [b'{}',b'[1,2]',b'{bad}',b'{"x":NaN}']:
            status,body,_=self.request('/api/run',payload);self.assertEqual(status,400,body);self.assertIn('error',json.loads(body))
        self.assertEqual(self.request('/api/run',b'{}','text/plain')[0],415)
        self.assertEqual(self.request('/api/nope',b'{}')[0],404)
