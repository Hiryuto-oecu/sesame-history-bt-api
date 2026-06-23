import sqlite3
import os
import logging
from datetime import datetime

logger = logging.getLogger("sesame_history.database")

class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """
        SQLiteデータベースとテーブルの初期化を行います。
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # 履歴テーブルの作成
                # id: SESAMEから取得したユニークな4バイトレコードID
                # history_type: 履歴タイプ (Lock, Unlock, Auto Lock, NFCなど)
                # timestamp: ロックデバイス上で記録されたエポックタイムスタンプ
                # history_tag: NFCカード名、指紋ID、手動などの詳細テキスト
                # sync_time: Webサーバー側でDBに同期した時刻
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS history (
                        id TEXT PRIMARY KEY,
                        history_type INTEGER NOT NULL,
                        timestamp INTEGER NOT NULL,
                        history_tag TEXT,
                        sync_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
                logger.info(f"Database initialized at {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    def insert_history(self, record_id: str, history_type: int, timestamp: int, history_tag: str) -> bool:
        """
        新しい履歴レコードを挿入します。
        すでに同じ record_id の履歴が存在する場合は無視し、新規挿入された場合は True を返します。
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO history (id, history_type, timestamp, history_tag) VALUES (?, ?, ?, ?)",
                    (record_id, history_type, timestamp, history_tag)
                )
                conn.commit()
                logger.debug(f"Inserted history record: {record_id}")
                return True
        except sqlite3.IntegrityError:
            # 重複キーエラー（すでに同一履歴を保存済み）
            return False
        except Exception as e:
            logger.error(f"Failed to insert history record {record_id}: {e}")
            return False

    def get_history(self, limit: int = 100, offset: int = 0):
        """
        保存されている履歴をタイムスタンプの降順（最新のイベント順）で取得します。
        """
        try:
            with self._get_connection() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id, history_type, timestamp, history_tag, sync_time FROM history ORDER BY timestamp DESC LIMIT ? OFFSET ?",
                    (limit, offset)
                )
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to get history: {e}")
            return []

    def get_total_count(self) -> int:
        """
        保存されている履歴の総件数を取得します。
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM history")
                return cursor.fetchone()[0]
        except Exception as e:
            logger.error(f"Failed to get total count: {e}")
            return 0
