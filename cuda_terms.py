"""Optional PyTorch helper. No Pi Explorer dependencies needed in its interpreter."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

# 72*k**3 fits in int64 up through this point. Above it, send the quadratic
# factors and let GMP apply the last factor. Never wrap a series coefficient.
CUBIC_LIMIT = 500_000
PAIR_LIMIT = 800_000_000
BATCH = 65536


def torch_python():
    root = Path(__file__).resolve().parent
    override = os.environ.get('PI_EXPLORER_TORCH_PYTHON')
    if override:
        return override
    config = root / '.torch-python'
    if config.exists():
        return config.read_text(encoding='utf-8-sig').strip()
    for name in ('.venv-cuda', '.venv-quadro'):
        path = root / name / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        if path.is_file():
            return str(path)
    return sys.executable


def factors(torch, device, start, end, cubic):
    k = torch.arange(start, end, device=device, dtype=torch.int64)
    p = (6*k-5)*(2*k-1)
    q = k*k
    if cubic:
        p *= 6*k-1
        q *= k
    return torch.stack((p, q, 13591409+545140134*k), dim=1).cpu().numpy()


def serve(terms):
    import torch
    if terms-1 > PAIR_LIMIT:
        raise ValueError('Term range needs arbitrary precision.')
    if not torch.cuda.is_available():
        raise RuntimeError('No usable CUDA device in this PyTorch installation.')
    # An enumerated GPU can still lack kernels in the installed PyTorch build.
    # Run real int64 operations before selecting a device.
    errors = []
    for device in range(torch.cuda.device_count()):
        try:
            target = f'cuda:{device}'
            if factors(torch,target,1,3,True).tolist() != [[5,1,558731543],[231,8,1103871677]]:
                raise ArithmeticError('CUDA integer self-test failed.')
            batch = 4096
            if hasattr(torch.cuda,'mem_get_info'):
                free, _ = torch.cuda.mem_get_info(device)
                batch = min(BATCH, max(256, free // 4096))
            info = {'name':torch.cuda.get_device_name(device), 'torch':str(torch.__version__),
                    'device':target, 'batch':batch}
            break
        except Exception as error:
            errors.append(str(error))
    else:
        raise RuntimeError('CUDA self-test failed. ' + ' '.join(errors)[:240])
    output = sys.stdout.buffer
    output.write(json.dumps(info).encode('ascii')+b'\n')
    output.flush()
    for start in range(1,terms,batch):
        block = factors(torch,target,start,min(terms,start+batch),terms-1<=CUBIC_LIMIT)
        output.write(block.tobytes())


def validate(block, start, cubic):
    """Check all columns via exact finite differences, including batch edges."""
    import numpy as np
    # Degree d is determined by d starting values and its constant d-th
    # difference. The integer recurrence is valid even modulo 2**64.
    for i, (p,q,l) in enumerate(block[:3].tolist(),start):
        if (p,q,l) != ((6*i-5)*(2*i-1)*((6*i-1) if cubic else 1),
                       i**(3 if cubic else 2),13591409+545140134*i):
            raise ArithmeticError('Invalid CUDA coefficient')
    checks = ((0,3,432),(1,3,6)) if cubic else ((0,2,24),(1,2,2))
    for column, degree, delta in (*checks,(2,1,545140134)):
        if not np.all(np.diff(block[:,column],n=degree)==delta):
            raise ArithmeticError('CUDA series verification failed')


def stream_terms(terms, info, cancelled, scratch):
    """Only keep one bounded transfer in memory. Kill the helper on cancellation."""
    import numpy as np
    if terms-1 > PAIR_LIMIT:
        raise ValueError('Term range needs arbitrary precision.')
    flags = subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    command = [torch_python(), str(Path(__file__).resolve()), str(terms)]
    with tempfile.TemporaryFile(dir=scratch) as log, subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=log, creationflags=flags) as proc:
        done = threading.Event()
        ready = threading.Event()
        deadline = time.monotonic()+60

        def watch():
            while not done.wait(.2):
                if cancelled() or (not ready.is_set() and time.monotonic()>deadline):
                    proc.kill()
                    break

        watcher = threading.Thread(target=watch,daemon=True)
        watcher.start()
        try:
            header = proc.stdout.readline(4096)
            ready.set()
            if not header:
                if cancelled():raise InterruptedError('Calculation cancelled')
                log.seek(0)
                raise RuntimeError(log.read().decode(errors='replace').strip()[-300:] or 'CUDA unavailable')
            info.update(json.loads(header))
            batch = info['batch']
            if not 1<=batch<=BATCH:raise ValueError('Invalid CUDA batch')
            cubic = terms-1 <= CUBIC_LIMIT
            for start in range(1,terms,batch):
                size = min(terms-start,batch)*24
                data = proc.stdout.read(size)
                if cancelled():raise InterruptedError('Calculation cancelled')
                if len(data)!=size:raise RuntimeError('CUDA transfer interrupted')
                block = np.frombuffer(data,dtype=np.int64).reshape(-1,3)
                validate(block,start,cubic)
                for k, (p,q,l) in enumerate(block.tolist(),start):
                    yield (p,q,l) if cubic else (p*(6*k-1),q*k,l)
        finally:
            done.set()
            watcher.join()
            if proc.poll() is None:proc.kill()


def select_interpreter():
    from tkinter import Tk, filedialog
    from storage import atomic_write
    window = Tk()
    window.withdraw()
    try:
        selected = filedialog.askopenfilename(parent=window, title='Choose a trusted PyTorch CUDA python.exe',
                                               filetypes=[('Python interpreter', 'python.exe')])
    finally:
        window.destroy()
    if not selected:
        print('No change.')
        return
    path = Path(selected)
    if path.name.lower()!='python.exe' or not path.is_file():
        raise ValueError('Select the python.exe inside your PyTorch installation.')
    print('Testing CUDA integer calculations...',flush=True)
    check = subprocess.run([str(path),str(Path(__file__).resolve()),'3'],capture_output=True,timeout=90)
    if check.returncode:
        raise RuntimeError(check.stderr.decode(errors='replace')[-500:])
    info = json.loads(check.stdout.partition(b'\n')[0])
    atomic_write(Path(__file__).resolve().parent/'.torch-python',str(path))
    print('CUDA ready on',info['name'],'with PyTorch',info['torch'])
    if os.environ.get('PI_EXPLORER_TORCH_PYTHON'):
        print('The PI_EXPLORER_TORCH_PYTHON environment variable takes precedence over this choice.')


if __name__ == '__main__':
    try:
        if sys.argv[1]=='--select':select_interpreter()
        else:serve(int(sys.argv[1]))
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
