"""SQLite 一致性快照；可压缩保存，失败时只清理本次不完整快照。"""
from datetime import datetime
import gzip
from pathlib import Path
import shutil
import sqlite3


def snapshot(conn, db_path, label, compressed=False):
    db_path = Path(db_path)
    raw = db_path.with_name(db_path.name + '.bak_' + label + '_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    zipped = raw.with_name(raw.name + '.gz')
    try:
        with sqlite3.connect(raw) as target:
            conn.backup(target)
            if target.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('数据库备份完整性检查未通过')
        if not compressed:
            return raw
        with raw.open('rb') as source, gzip.open(zipped, 'wb') as target:
            shutil.copyfileobj(source, target)
        # 读完压缩文件确认 CRC 可校验，后续恢复先 gzip 解压即可。
        with gzip.open(zipped, 'rb') as source:
            while source.read(1024 * 1024):
                pass
        raw.unlink()
        return zipped
    except Exception:
        for path in (raw, raw.with_name(raw.name + '-journal'), zipped):
            path.unlink(missing_ok=True)
        raise
