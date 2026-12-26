"""Storage switching, GPU arithmetic and CPU-only regression checks."""
import hashlib
import json
import os
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import cuda_terms
import engine
import locations
import resource_plan as plan
import server
import storage


class LocationTests(unittest.TestCase):
    def test_select_restore_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            data=root/'π digits'
            scratch=root/'work'
            exports=root/'output'
            settings=dict(data=str(data),scratch=str(scratch),exports=str(exports))
            paths=locations.parse(settings,root)
            paths.prepare()
            value=engine.compute_pi(98)
            (data/'pi-98.txt').write_text(value)
            with patch.multiple(server,ROOT=root,DATA=root/'data',DIGITS=b'',STATE={'busy':False},
                                PATHS=locations.parse({},root),JOBS={}):
                server.change_locations(settings)
                self.assertEqual(locations.read(root),paths)
                self.assertEqual(server.STATE['count'],98)
                self.assertEqual(server.PATHS.jobs,scratch/'native-output')
                first=locations.export_digits(server.DIGITS,exports)
                second=locations.export_digits(server.DIGITS,exports)
                self.assertNotEqual(first,second)
                self.assertEqual(first.read_text(),'3.'+value)
                server.STATE['busy']=True
                with self.assertRaises(ValueError):server.change_locations({})
                server.STATE['busy']=False
                with self.assertRaises(ValueError):server.change_locations({'data':'relative'})
                self.assertEqual(server.DATA,data)
                server.change_locations({})
                self.assertEqual(server.STATE['count'],0)
                self.assertEqual(server.DATA,root/'data')
                self.assertEqual((data/'pi-98.txt').read_text(),value)
                server.change_locations(settings)
                self.assertEqual(server.DIGITS[:],value.encode())
                server.DIGITS.close()

    def test_separate_disk_reserves(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp).resolve()
            other=SimpleNamespace(stat=lambda:SimpleNamespace(st_dev=-1))
            staged=SimpleNamespace(parent=other)
            with patch.object(locations,'jobs_for',return_value=staged),patch.object(plan.shutil,'disk_usage') as usage:
                usage.return_value=SimpleNamespace(free=plan.DISK_RESERVE+1010)
                with self.assertRaisesRegex(OSError,'scratch'):
                    plan.disk_budget(data,1000,20,True,plan.DISK_RESERVE+1000)
                usage.return_value=SimpleNamespace(free=plan.DISK_RESERVE+1020)
                with self.assertRaisesRegex(OSError,'Not enough'):
                    plan.disk_budget(data,1000,20,True,plan.DISK_RESERVE+999)
                report=plan.disk_budget(data,1000,20,True,plan.DISK_RESERVE+1000)
                self.assertTrue(report['separateVolumes'])
                self.assertEqual(report['peakDiskBytes'],2020)

    def test_cross_volume_cancel_and_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/'source'
            target=root/'pi-100.txt'
            source.write_text(engine.compute_pi(100))
            real=Path.stat
            def stat(path,*args,**kwargs):
                if path==source:
                    return SimpleNamespace(st_dev=-1,st_size=real(path).st_size)
                return real(path,*args,**kwargs)
            with patch.object(Path,'stat',stat),patch.object(engine.resource_plan.shutil,'disk_usage',return_value=SimpleNamespace(free=4*plan.GIB)):
                with self.assertRaises(InterruptedError):engine.publish_output(source,target,lambda:True)
                self.assertTrue(source.exists())
                self.assertFalse(target.exists())
                self.assertFalse(list(root.glob('*.part')))
                engine.publish_output(source,target,lambda:False)
                self.assertFalse(source.exists())
                self.assertEqual(target.read_text(),engine.compute_pi(100))

    def test_cancelled_write_does_not_replace_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'existing.txt'
            path.write_text('old')
            with self.assertRaises(InterruptedError):
                storage.write_digits(path,'1415',hashlib.sha256(),lambda:True)
            self.assertEqual(path.read_text(),'old')
            self.assertFalse(list(path.parent.glob('*.part')))


class ArithmeticTests(unittest.TestCase):
    def test_integer_validation_and_overflow_boundary(self):
        for start,cubic in ((1,True),(499990,True),(500001,False),(799999990,False)):
            data=np.array([[(6*k-5)*(2*k-1)*((6*k-1) if cubic else 1),
                            k**(3 if cubic else 2),13591409+545140134*k]
                           for k in range(start,start+10)],dtype=np.int64)
            cuda_terms.validate(data,start,cubic)
            data[-1,0]+=1
            with self.assertRaises(ArithmeticError):cuda_terms.validate(data,start,cubic)

    def test_hybrid_series_matches_independent_mpfr(self):
        for n in (1,14,15,987,150000):
            terms=(( (6*k-5)*(2*k-1)*(6*k-1),k**3,13591409+545140134*k)
                   for k in range(1,(n+32)//14+1))
            expected=engine.compute_pi(n,'mpfr')
            self.assertEqual(engine.compute_pi(n,factors=terms),expected)
            self.assertEqual(engine.compute_pi(n),expected)

    def test_unavailable_cuda_retries_cpu_and_reports_actual_device(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'PI_EXPLORER_TORCH_PYTHON':str(Path(tmp)/'missing')}):
            engine.worker(1000,'cuda',tmp)
            info=json.loads((Path(tmp)/'pi-1000.json').read_text())
            self.assertEqual(info['method'],'chudnovsky')
            self.assertIn('CUDA unavailable',info['fallback'])
            self.assertEqual((Path(tmp)/'pi-1000.txt').read_text(),engine.compute_pi(1000,'mpfr'))

    def test_streamed_statistics_across_single_and_multi_chunk_runs(self):
        rng=random.Random(137)
        for data in (b'1122233345555', b'9'*120, bytes(rng.choices(b'0123',k=999))):
            for size in (1,3,11,101):
                class Data:
                    def __len__(self):return len(data)
                    def chunks(self):
                        for i in range(0,len(data),size):yield data[i:i+size]
                stats=engine.statistics(Data())
                self.assertEqual(stats['counts'],[data.count(bytes([ch])) for ch in range(48,58)])
                import re
                run=max(re.finditer(rb'([0-9])\1*',data),key=lambda match:len(match[0]))
                self.assertEqual(stats['longestRun'],dict(position=run.start()+1,digit=run[1].decode(),length=len(run[0])))


if __name__=='__main__':unittest.main()
