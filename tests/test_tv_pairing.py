import os,tempfile,unittest,sys,io,json
from pathlib import Path
from unittest.mock import patch
from email.message import Message
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"portal"))
import tv_pairing as p

class PairingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"TV_PAIRING_ENABLED":"true","TV_PAIRING_STATE_DIR":self.tmp.name,"SMTP_ADMIN_EMAIL":"owner@example.com"})
        self.env.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.env.stop)
        self.token="a"*64
        self.commitment=p.digest(self.token)
    def test_lifecycle(self):
        result=p.begin(self.commitment)
        self.assertFalse(p.authorized("Bearer "+self.token))
        self.assertFalse(p.authorized("Bearer "+self.commitment))
        self.assertEqual(p.inspect_code(result["code"])["hint"],result["hint"])
        p.approve(result["code"])
        self.assertTrue(p.authorized("Bearer "+self.token))
        self.assertFalse(p.authorized("Bearer "+"b"*64))
        with self.assertRaises(ValueError): p.approve(result["code"])
        p.revoke(p.listing()["devices"][0]["id"])
        self.assertFalse(p.authorized("Bearer "+self.token))
    def test_expiration(self):
        with patch.object(p.time,"time",return_value=1000): result=p.begin(self.commitment)
        with patch.object(p.time,"time",return_value=1301):
            with self.assertRaises(ValueError): p.approve(result["code"])
    def test_disabled(self):
        p.approve(p.begin(self.commitment)["code"])
        with patch.dict(os.environ,{"TV_PAIRING_ENABLED":"false"}):
            self.assertFalse(p.authorized("Bearer "+self.token))
    def test_invalid_and_duplicate(self):
        with self.assertRaises(ValueError): p.begin("bad")
        p.begin(self.commitment)
        with self.assertRaises(ValueError): p.begin(self.commitment)
    def test_pending_cap(self):
        for i in range(20): p.begin(format(i,"064x"))
        with self.assertRaises(BlockingIOError): p.begin(self.commitment)
    def test_electrical_payload_requires_an_approved_device(self):
        class Handler:
            def __init__(self):
                self.path="/api/device/v2/live"
                self.headers=Message()
                self.headers["Authorization"]="Bearer "+"a"*64
                self.result=None
            def scheduler_json(self,status,data): self.result=(status,data)
        payload={"dashboard":{"electrical":{"phases":{"l1":{"load_power_w":245}}}}}
        with patch("tv_dashboard.dashboard",return_value=payload) as dashboard:
            handler=Handler()
            self.assertTrue(p.route(handler,"GET"))
            self.assertEqual(handler.result[0],403)
            dashboard.assert_not_called()
            p.approve(p.begin(self.commitment)["code"])
            self.assertTrue(p.route(handler,"GET"))
            self.assertEqual(handler.result,(200,payload))
            dashboard.assert_called_once()
            self.assertTrue(p.route(handler,"POST"))
            self.assertEqual(handler.result[0],405)

    def test_admin_and_write_rejections(self):
        class Handler:
            def __init__(self,path):
                self.path=path
                self.headers=Message()
                self.headers["Authorization"]="Bearer "+"a"*64
                self.result=None
            def scheduler_json(self,status,data): self.result=status
        h=Handler("/api/settings/devices")
        with patch("access_auth.verify_token",return_value=None):
            self.assertTrue(p.route(h,"GET"))
            self.assertEqual(h.result,403)
        with patch("access_auth.verify_token",return_value={"email":"owner@example.com"}), patch("access_auth.same_origin",return_value=False):
            self.assertTrue(p.route(h,"POST"))
            self.assertEqual(h.result,403)
        h=Handler("/api/device/v2/live")
        self.assertTrue(p.route(h,"POST"))
        self.assertEqual(h.result,405)
        self.assertFalse(p.route(Handler("/api/scheduler"),"GET"))


    def test_outage_catalog_and_selection_require_device_auth(self):
        class Handler:
            def __init__(self,query):
                self.path="/api/device/v2/live?"+query
                self.headers=Message()
                self.headers["Authorization"]="Bearer "+"a"*64
                self.result=None
            def scheduler_json(self,status,data): self.result=(status,data)
        queries=("catalog=regions","catalog=operators&region=UA-46","region=UA-46&operator=lvivoblenergo&group=1.2")
        with patch("tv_dashboard.live_query",return_value={"ok":True}) as live:
            for query in queries:
                handler=Handler(query)
                p.route(handler,"GET")
                self.assertEqual(handler.result[0],403)
            live.assert_not_called()
            p.approve(p.begin(self.commitment)["code"])
            for query in queries:
                handler=Handler(query)
                p.route(handler,"GET")
                self.assertEqual(handler.result,(200,{"ok":True}))
                live.assert_called_with(query)
                p.route(handler,"POST")
                self.assertEqual(handler.result[0],405)
        handler=Handler("catalog=operators&region=bad")
        p.route(handler,"GET")
        self.assertEqual(handler.result[0],400)
