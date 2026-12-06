import unittest
from pairing import Pairing
from sources import SourceError
class PairingTests(unittest.TestCase):
    def setUp(self):self.now=0;self.p=Pairing(clock=lambda:self.now)
    def test_fresh_pc_needs_qr(self):self.assertEqual(self.p.snapshot(),{'paired':False,'phone_online':False})
    def test_register_and_timeout(self):
        self.p.register('phone_test_123456789','Redmi');self.assertEqual(self.p.snapshot(),{'paired':True,'phone_online':True});self.now=45;self.assertEqual(self.p.snapshot(),{'paired':True,'phone_online':False});self.p.ping('phone_test_123456789');self.assertTrue(self.p.snapshot()['phone_online'])
    def test_persistence_is_not_online(self):
        p=Pairing({'phone_test_123456789':'Redmi'});self.assertEqual(p.snapshot(),{'paired':True,'phone_online':False})
    def test_registration_validation(self):
        for identity,name in [('short','Phone'),('../unsafe_path_here','Phone'),('valid_phone_123456',''),('valid_phone_123456','a'*61)]:
            with self.assertRaises(SourceError):self.p.register(identity,name)
    def test_limit_and_existing_update(self):
        for i in range(8):self.p.register('phone_id_number_'+str(i),'Android')
        self.p.register('phone_id_number_0','Redmi')
        with self.assertRaises(SourceError):self.p.register('phone_id_number_8','Android')
    def test_unknown_heartbeat_rejected(self):
        with self.assertRaises(SourceError):self.p.ping('unpaired')
if __name__=='__main__':unittest.main()
