import unittest
from unittest.mock import patch
from mining_network import reports,summary
import server
TIP='a'*64
CHAIN={'blocks':18923,'bestblockhash':TIP}
def row(i=1,**kw):
    r=dict(node_id='02'+format(i,'064x'),name='Miner',mode='hybrid',running=True,height=18924,parent=TIP,rx_hps=2,sha_hps=1000,timestamp=100,age=0)
    r.update(kw);return r
def calc(*rows):return summary(reports({'reports':list(rows)},TIP),TIP,18923,True)
class Stats(unittest.TestCase):
    def test_sum(self):
        s=calc(row(),row(2,sha_hps=2000));self.assertEqual((s['sha_hps'],s['rx_hps'],s['same_tip_miners']),(3000,4,2))
    def test_dedup(self):self.assertEqual(calc(row(),row(timestamp=101,sha_hps=2000))['sha_hps'],2000)
    def test_exclude_stale_idle_fork_height(self):
        s=calc(row(),row(2,age=90),row(3,running=False,mode='idle',rx_hps=0,sha_hps=0),row(4,parent='b'*64),row(5,height=18925),row(6,age=180));self.assertEqual((s['active_reporting_nodes'],s['same_tip_miners'],s['excluded_miners'],s['sha_hps']),(3,1,2,1000))
    def test_missing_vs_zero(self):
        self.assertIsNone(calc()['sha_hps']);s=calc(row(sha_hps=0),row(2,sha_hps=-1));self.assertEqual((s['sha_hps'],s['sha_hps_reporters']),(0,1));self.assertIsNone(calc(row(sha_hps=-1))['sha_hps'])
    def test_unsupported(self):
        self.assertIsNone(summary([],TIP,18923,False)['same_tip_miners']);self.assertIsNone(summary([],TIP,18923,None)['active_reporting_nodes'])
    def test_tip_changed(self):
        with patch.object(server,'rpc',return_value={'reports':[row()]}),patch.object(server,'safe',return_value='b'*64):
            self.assertIsNone(server.mining_report_snapshot(CHAIN)[1]['sha_hps'])
    def test_status_consistency(self):
        data={'reports':[row()]};mapping={'getblockchaininfo':CHAIN,'getnetworkinfo':{'connections':1},'getmempoolinfo':{},'getnetworkhashps':5140624045,'getminingnetwork':data,'getbestblockhash':TIP,'getpeerinfo':[]}
        with patch.object(server,'rpc',side_effect=lambda m,*a:mapping[m]):
            s=server.status();n=server.network_activity(True);self.assertEqual(s['mining_summary'],n['summary']);self.assertEqual(s['hashrate'],5140624045)
    def test_bad_mode(self):self.assertEqual(calc(row(mode=[]))['same_tip_miners'],0)
