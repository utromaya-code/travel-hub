import os
import secrets
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient

temp=tempfile.TemporaryDirectory()
os.environ.update(CLUB_TOKEN_TEST='1',CLUB_DB=temp.name+'/test.sqlite', CLUB_BOT_TOKEN='1234:'+secrets.token_hex(18),CLUB_PASSWORD=secrets.token_urlsafe(27),CLUB_CHAT_ID='123456')
import app

class TestInbox(unittest.TestCase):
    def setUp(self):
        app.init()
        self.c=TestClient(app.app)
        self.auth=('club',app.PASS)
        self.data={'handle':str(uuid4()),'name':'<em>Тест</em>','contact':'@audit_example','consent':True,'trip':'club','tags':{'utm_source':'chatgpt.com'}}
        with app.db() as c:
            c.execute('DELETE FROM leads')
            c.execute('DELETE FROM throttle')
    def send(self,data,origin='https://shunyata-club.ru'):
        return self.c.post('/v1/leads',json=data,headers={'origin':origin})
    def test_submit(self):
        for trip,(_,url) in app.TOURS.items():
            data=dict(self.data,handle=str(uuid4()),trip=trip)
            for _ in range(2):
                response=self.send(data,url)
                self.assertEqual(response.status_code,201)
                self.assertEqual(response.json(),{'saved':True})
        with app.db() as c:self.assertEqual(c.execute('select count(*) from leads').fetchone()[0],6)
    def test_errors(self):
        self.assertEqual(self.send(self.data,'https://kanchenjunga.ru').status_code,403)
        self.assertEqual(self.send(dict(self.data,consent=False)).status_code,422)
        self.assertEqual(self.send(dict(self.data,comment='z'*1201)).status_code,422)
        self.assertEqual(self.send(dict(self.data,email='bad')).status_code,422)
        self.assertEqual(self.c.get('/inbox').status_code,401)
        self.assertEqual(self.c.get('/inbox/1').status_code,401)
        for i in range(12):self.assertEqual(self.send(dict(self.data,handle=str(uuid4()))).status_code,201)
        self.assertEqual(self.send(self.data).status_code,429)
    def test_retry(self):
        self.send(self.data)
        with patch.object(app,'urlopen',side_effect=TimeoutError()):
            self.assertTrue(app.process())
        with app.db() as c:
            row=c.execute('select * from leads').fetchone()
            self.assertTrue(row['sent'] is None and row['retry']>0)
            c.execute('update leads set retry=0')
        with patch.object(app,'urlopen') as fn:
            fn.return_value.__enter__.return_value.read.return_value=b'{"ok":true,"result":{"chat":{"id":123456}}}'
            self.assertTrue(app.process())
            txt=fn.call_args.args[0].data
            self.assertNotIn(b'audit_example',txt)
            self.assertIn(b'/inbox/',txt)
            self.assertFalse(app.process())
        n=row['id']
        r=self.c.get(f'/inbox/{n}',auth=self.auth)
        self.assertTrue('&lt;em&gt;' in r.text and '@audit_example' in r.text)
        self.assertEqual(self.c.post(f'/inbox/{n}/delete',auth=self.auth).status_code,403)
        for action in ('contacted','delete'):
            self.assertEqual(self.c.post(f'/inbox/{n}/{action}',headers={'origin':app.ROOT},auth=self.auth,follow_redirects=False).status_code,303)
        self.assertEqual(self.c.get(f'/inbox/{n}',auth=self.auth).status_code,404)
if __name__=='__main__':unittest.main()
