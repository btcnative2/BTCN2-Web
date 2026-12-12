import unittest, threading
from asic_multi import Coverage, Monitor, Bridge
from unittest.mock import Mock

class TicketCoverageTests(unittest.TestCase):
    def test_job_expiry_and_wait(self):
        c=Coverage(0);c.set('waiting_ticket',0);c.set('job',4,20)
        r=c.snapshot(40);self.assertEqual((r['job_seconds'],r['ticket_wait_seconds'],r['other_seconds']),(16,24,0));self.assertEqual(r['coverage_pct'],40);self.assertEqual(r['status'],'critical');self.assertEqual(r['current_wait_seconds'],20);self.assertEqual(r['jobs_expired'],1)
        self.assertEqual(c.snapshot(50)['jobs_expired'],1)
    def test_rolling_window_and_bins(self):
        c=Coverage(0);c.set('job',0,16);c.set('waiting_ticket',16);c.set('job',70,86)
        r=c.snapshot(90);self.assertEqual(r['sample_seconds'],60);self.assertEqual(r['job_seconds'],16);self.assertEqual(r['ticket_wait_seconds'],44)
        for k,v in [('job',16),('waiting_ticket',44),('other',0)]:self.assertEqual(sum(b[k] for b in r['history']),v)
    def test_other_pauses_not_ticket_shortage(self):
        c=Coverage(0);c.set('node_paused',0);c.set('job',40,56);c.set('job',55,71)
        r=c.snapshot(60);self.assertEqual(r['ticket_coverage_pct'],100);self.assertEqual(r['other_seconds'],40);self.assertEqual(r['status'],'optimal');self.assertAlmostEqual(r['coverage_pct'],33.33)
        c.set('tip_changed',60);self.assertEqual(c.snapshot(65)['status'],'tip_changed');c.set('submitting',65);self.assertEqual(c.snapshot(70)['status'],'submitting')
    def test_warmup_zero_and_recovery(self):
        c=Coverage(0);c.set('waiting_ticket',0);self.assertEqual(c.snapshot(19)['status'],'warming_up');self.assertEqual(c.snapshot(20)['status'],'waiting_ticket')
        c.set('job',20,36)
        for i in range(35,81,15):c.set('job',i,i+16)
        self.assertEqual(c.snapshot(80)['status'],'optimal')
    def test_disconnect_excluded(self):
        now=[0];m=Monitor(lambda:now[0]);m.add('a','a','127.0.0.1','test');m.activity('a','waiting_ticket');now[0]=25;m.change('a',online=False);now[0]=45;r=m.snapshot()[0]['ticket_capacity'];self.assertEqual(r['sample_seconds'],25);self.assertEqual(r['status'],'offline');self.assertEqual(r['current_wait_seconds'],0)
    def test_independent_workers(self):
        now=[0];m=Monitor(lambda:now[0]);m.add('a','a','127.0.0.1','test');m.add('b','b','127.0.0.1','test');m.activity('a','waiting_ticket');m.activity('b','job',16);now[0]=15;m.activity('b','job',31);now[0]=30;a,b=m.snapshot();self.assertEqual(a['ticket_capacity']['status'],'waiting_ticket');self.assertEqual(b['ticket_capacity']['status'],'optimal')
    def test_alert_rate_limit_and_recovery(self):
        log=Mock();b=Bridge(Mock(),Mock(),'addr','x','127.0.0.1',threading.Event(),Mock(),log,Mock());now=[0];b.monitor=Monitor(lambda:now[0]);b.monitor.add('a','a','127.0.0.1','test');b.monitor.activity('a','waiting_ticket');now[0]=30;b.capacity_alerts();b.capacity_alerts();self.assertEqual(log.call_count,1);self.assertIn('waiting_ticket',log.call_args.args[0]);b.monitor.activity('a','job',46)
        for i in range(45,91,15):now[0]=i;b.monitor.activity('a','job',i+16)
        now[0]=90;b.capacity_alerts();self.assertEqual(log.call_count,2);self.assertIn('recovered',log.call_args.args[0])
