import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from backend.app import init_db, handler_for

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name)/'test.db'
        init_db(self.db)
        self.server = ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.db))
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.temp.cleanup()
    def request(self, path, method='GET', data=None):
        req = Request(f'http://127.0.0.1:{self.server.server_port}/api'+path, method=method, data=json.dumps(data).encode() if data is not None else None, headers={'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=3) as res: return res.status,json.load(res)
        except HTTPError as res:
            with res:
                return res.code,json.load(res)
    def add(self, **kwargs):
        row = dict(kind='expense',category='Food',amount='12.34',date='2026-12-01',note='Lunch'); row.update(kwargs)
        return self.request('/transactions','POST',row)
    def test_create_and_list(self):
        status,row = self.add(); self.assertEqual(status,201); self.assertEqual(row['amount_cents'],1234)
        self.assertEqual(self.request('/transactions?month=2026-12')[1],[row])
    def test_update_and_delete(self):
        _,row = self.add(); p=f"/transactions/{row['id']}"
        self.assertEqual(self.request(p,'PUT',dict(kind='expense',category='Travel',amount='20.00',date='2026-12-01'))[0],200)
        self.assertEqual(self.request('/transactions?month=2026-12')[1][0]['amount_cents'],2000)
        self.assertEqual(self.request(p,'DELETE')[0],200); self.assertEqual(self.request(p,'DELETE')[0],404)
    def test_summary_and_budget(self):
        self.add(); self.add(kind='income',amount='100',category='Pay'); self.add(amount='5.66'); self.add(amount='50',date='2026-11-01')
        self.assertEqual(self.request('/budget','PUT',{'month':'2026-12','amount':'60'})[0],200)
        s=self.request('/summary?month=2026-12')[1]
        self.assertEqual((s['income_cents'],s['expense_cents'],s['balance_cents'],s['budget_cents']),(10000,1800,8200,6000))
        self.assertEqual(s['categories'],[{'category':'Food','amount_cents':1800}])
    def test_validation(self):
        for invalid in ('0','-3','1.234','NaN','abc'):
            self.assertEqual(self.add(amount=invalid)[0],400)
        self.assertEqual(self.add(date='2026-02-30')[0],400); self.assertEqual(self.add(kind='unknown')[0],400)
        self.assertEqual(self.request('/summary?month=2026-13')[0],400)
    def test_month_isolation(self):
        self.add(date='2026-11-30'); self.assertEqual(self.request('/transactions?month=2026-12')[1],[])
    def test_budget_overwrite(self):
        for amt in ('100','50'):
            self.assertEqual(self.request('/budget','PUT',{'month':'2026-12','amount':amt})[0],200)
        self.assertEqual(self.request('/summary?month=2026-12')[1]['budget_cents'],5000)

if __name__=='__main__': unittest.main()
