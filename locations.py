"""Per-installation storage choices. Only the small settings file stays by the app."""
from dataclasses import dataclass
import json
from pathlib import Path
import tempfile
from storage import atomic_write

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Locations:
    data: Path
    scratch: Path
    exports: Path | None

    @property
    def jobs(self):
        return self.scratch / 'native-output'

    def public(self):
        return {'data': str(self.data), 'scratch': str(self.scratch),
                'exports': str(self.exports or ''), 'defaultData': str(ROOT / 'data')}

    def prepare(self):
        for folder in dict.fromkeys((self.data, self.scratch, self.exports)):
            if folder:
                folder.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryFile(dir=folder):
                    pass
        if self.jobs.resolve() != self.jobs:
            raise ValueError('Choose a scratch folder without a redirected native-output directory.')


def parse(settings, root=ROOT):
    def folder(key, default):
        value = settings.get(key, '')
        if not isinstance(value, str):
            raise ValueError('Choose an absolute folder path.')
        if not value.strip():
            return default
        path = Path(value.strip()).expanduser()
        if not path.is_absolute():
            raise ValueError('Enter an absolute path for ' + key)
        return path.resolve()

    data = folder('data', root / 'data')
    return Locations(data, folder('scratch', data), folder('exports', None))


def read(root=ROOT):
    path = root / '.local-settings.json'
    return parse(json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}, root)


def save(paths, root=ROOT):
    values = paths.public()
    # An empty path tracks the installation or data directory if it moves.
    if paths.data == root / 'data':
        values['data'] = ''
    if paths.scratch == paths.data:
        values['scratch'] = ''
    del values['defaultData']
    atomic_write(root / '.local-settings.json', json.dumps(values, indent=2))


def jobs_for(folder):
    folder = Path(folder).resolve()
    selected = read()
    return selected.jobs if selected.data == folder else folder / 'native-output'


def export_digits(store, folder):
    """Stream without decoding a whole dataset or replacing a previous export."""
    name = f'{store.constant}-{len(store)}-decimal-places'
    for i in range(10000):
        target = folder / (name + (f' ({i})' if i else '') + '.txt')
        try:
            stream = target.open('xb')
        except FileExistsError:
            continue
        try:
            with stream:
                stream.write(f'{store.integerPart}.'.encode('ascii'))
                for chunk in store.chunks():
                    stream.write(chunk)
            return target
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    raise FileExistsError('Choose a different export directory.')


def choose_folder():
    # Tk dialogs must run on the main thread, in their own short-lived process.
    import tkinter as tk
    from tkinter.filedialog import askdirectory
    window = tk.Tk()
    window.withdraw()
    try:
        return askdirectory(parent=window, title='Choose a Pi Explorer folder')
    finally:
        window.destroy()


if __name__ == '__main__':
    print(json.dumps(choose_folder()))
