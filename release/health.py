"""Only probe loopback, even when the expected public Host is configured."""
from http.client import HTTPConnection
from urllib.parse import urlsplit
import json, os
origin=urlsplit(os.environ.get('STRATA_ORIGIN','http://127.0.0.1:8000'))
conn=HTTPConnection('127.0.0.1',int(os.getenv('HEALTH_PORT','8000')),timeout=4)
conn.request('GET','/health',headers={'Host':origin.netloc})
res=conn.getresponse()
raise SystemExit(0 if res.status==200 and json.load(res).get('status')=='ok' else 1)
