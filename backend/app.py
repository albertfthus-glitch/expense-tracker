"""Small JSON REST API for an expense tracker, using the Python standard library."""
import argparse
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data' / 'expenses.db'

def connect(db):
    db = Path(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    return con

def init_db(db):
    with closing(connect(db)) as con, con:
        con.executescript('''CREATE TABLE IF NOT EXISTS transactions (
          id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
          category TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
          date TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
          CREATE TABLE IF NOT EXISTS budgets (month TEXT PRIMARY KEY, amount_cents INTEGER NOT NULL CHECK(amount_cents >= 0));
          CREATE INDEX IF NOT EXISTS transactions_date ON transactions(date);''')

def cents(value, allow_zero=False):
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n != n.quantize(Decimal('.01')) or n < 0 or (not allow_zero and n == 0) or n > 100000000:
            raise ValueError
        return int(n * 100)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Amount must be a valid nonnegative dollar amount with up to two decimals' if allow_zero else 'Amount must be positive with up to two decimals')

def valid_month(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}', value):
        raise ValueError('Month must be YYYY-MM')
    date.fromisoformat(value + '-01')
    return value

def transaction(data):
    if not isinstance(data, dict): raise ValueError('Expected a JSON object')
    kind = data.get('kind')
    category = str(data.get('category') or '').strip()
    note = str(data.get('note') or '').strip()
    if kind not in ('income','expense'): raise ValueError('Invalid transaction type')
    if not category or len(category) > 60 or len(note) > 250: raise ValueError('Category is required; category or note is too long')
    day = date.fromisoformat(str(data.get('date'))).isoformat()
    return kind, category, cents(data.get('amount')), day, note

def handler_for(db):
    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def read_json(self):
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16384: raise ValueError('Invalid request body size')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict): raise ValueError('Expected a JSON object')
            return data
        def route(self):
            path = urlsplit(self.path)
            query = parse_qs(path.query)
            method = self.command
            try:
                with closing(connect(db)) as con, con:
                    if path.path == '/api/transactions':
                        if method == 'GET':
                            month = valid_month(query.get('month',[date.today().strftime('%Y-%m')])[0])
                            rows = con.execute('SELECT * FROM transactions WHERE substr(date,1,7)=? ORDER BY date DESC,id DESC',(month,)).fetchall()
                            return self.send_json(200,[dict(r) for r in rows])
                        if method == 'POST':
                            values = transaction(self.read_json())
                            cur = con.execute('INSERT INTO transactions(kind,category,amount_cents,date,note) VALUES(?,?,?,?,?)',values)
                            row = con.execute('SELECT * FROM transactions WHERE id=?',(cur.lastrowid,)).fetchone()
                            con.commit()
                            return self.send_json(201,dict(row))
                    match = re.fullmatch(r'/api/transactions/(\d+)',path.path)
                    if match and method in ('PUT','DELETE'):
                        ident = int(match[1])
                        if method == 'PUT':
                            values = transaction(self.read_json())
                            cur = con.execute('UPDATE transactions SET kind=?,category=?,amount_cents=?,date=?,note=? WHERE id=?',(*values,ident))
                        else:
                            cur = con.execute('DELETE FROM transactions WHERE id=?',(ident,))
                        if not cur.rowcount: return self.send_json(404,{'error':'Transaction not found'})
                        con.commit()
                        return self.send_json(200,{'ok':True})
                    if path.path == '/api/budget' and method == 'PUT':
                        data = self.read_json()
                        month = valid_month(data.get('month'))
                        amount = cents(data.get('amount'),True)
                        con.execute('INSERT INTO budgets VALUES(?,?) ON CONFLICT(month) DO UPDATE SET amount_cents=excluded.amount_cents',(month,amount))
                        con.commit()
                        return self.send_json(200,{'ok':True})
                    if path.path == '/api/summary' and method == 'GET':
                        month = valid_month(query.get('month',[date.today().strftime('%Y-%m')])[0])
                        totals = dict(con.execute('SELECT kind,SUM(amount_cents) FROM transactions WHERE substr(date,1,7)=? GROUP BY kind',(month,)).fetchall())
                        categories = con.execute("SELECT category,SUM(amount_cents) AS amount_cents FROM transactions WHERE kind='expense' AND substr(date,1,7)=? GROUP BY category ORDER BY amount_cents DESC",(month,)).fetchall()
                        budget = con.execute('SELECT amount_cents FROM budgets WHERE month=?',(month,)).fetchone()
                        income, expense = totals.get('income',0),totals.get('expense',0)
                        return self.send_json(200,{'income_cents':income,'expense_cents':expense,'balance_cents':income-expense,'budget_cents':budget[0] if budget else None,'categories':[dict(r) for r in categories]})
                    return self.send_json(404,{'error':'Endpoint not found'})
            except (ValueError, TypeError, OverflowError) as exc:
                return self.send_json(400,{'error':str(exc)})
            except sqlite3.Error:
                return self.send_json(500,{'error':'Database error'})
        do_GET = do_POST = do_PUT = do_DELETE = route
    return Handler

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--db',type=Path,default=DB)
    args = parser.parse_args()
    init_db(args.db)
    server = ThreadingHTTPServer(('127.0.0.1',args.port),handler_for(args.db))
    print(f'API: http://127.0.0.1:{args.port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__ == '__main__': main()
