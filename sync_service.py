import asyncio
import logging
import traceback
from typing import Optional

from database import Database
from config import settings
from sesame_ble import Sesame5WithHistory

# ログ設定
logger = logging.getLogger("sesame_history.sync_service")

class SyncService:
    """
    定期的なBLE経由の履歴同期処理を管理するバックグラウンドサービス。
    """
    def __init__(self, db: Database):
        self.db = db
        self.is_running = False
        self._task: Optional[asyncio.Task] = None
        self._sync_lock = asyncio.Lock()  # 重複同期の防止用

    def start(self):
        """
        バックグラウンド同期タスクを開始します。
        """
        if not self.is_running:
            self.is_running = True
            self._task = asyncio.create_task(self._sync_loop())
            logger.info("Background synchronization service started.")

    def stop(self):
        """
        バックグラウンド同期タスクを停止します。
        """
        if self.is_running:
            self.is_running = False
            if self._task:
                self._task.cancel()
            logger.info("Background synchronization service stopped.")

    async def _sync_loop(self):
        """
        同期のメインループ。一定の間隔（settings.sync_interval）で同期を実行します。
        """
        # 初回起動時はサーバーの起動完了を少し待ってから開始する
        await asyncio.sleep(5)
        
        while self.is_running:
            try:
                # デバイスの設定値チェック
                if (settings.sesame_mac_address == "00:00:00:00:00:00" or 
                        settings.sesame_secret_key == "00000000000000000000000000000000"):
                    logger.warning("SESAME address or secret key is not configured. Skipping synchronization. Please configure your '.env' file.")
                else:
                    await self.sync_now()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error encountered in sync loop: {e}\n{traceback.format_exc()}")
            
            # インターバル待機（設定変更に追従できるよう、短いスリープを重ねてキャンセルに反応しやすくする）
            interval = max(10, settings.sync_interval)
            for _ in range(int(interval / 10)):
                if not self.is_running:
                    break
                await asyncio.sleep(10)

    async def sync_now(self) -> int:
        """
        BLE経由でSESAMEデバイスに接続し、履歴を取得してSQLiteに同期する1回限りの処理。
        同期された新規履歴の件数を返します。
        """
        if self._sync_lock.locked():
            logger.warning("Sync is already in progress. Skipping this trigger.")
            return 0

        async with self._sync_lock:
            logger.info(f"Starting BLE synchronization for Sesame device at: {settings.sesame_mac_address}")
            processed_count = 0
            
            try:
                # Sesame5WithHistory は async context managerに対応 (ログイン&切断を自動でハンドリング)
                async with Sesame5WithHistory(
                    settings.sesame_mac_address,
                    secret_key=settings.sesame_secret_key,
                    reconnect_attempts=2
                ) as sesame:
                    logger.info("Connected and logged in to Sesame device.")
                    
                    while True:
                        # 1件履歴を取得 (最古の履歴)
                        record = await sesame.read_oldest_history()
                        if record is None:
                            logger.info("No more history records on the device.")
                            break
                        
                        record_id = record["record_id"]
                        history_type = record["history_type"]
                        timestamp = record["timestamp"]
                        history_tag = record["history_tag"]
                        
                        logger.info(f"Fetched history: ID={record_id}, Type={record['history_type_name']}, Tag={history_tag}")
                        
                        # DBへの挿入
                        # 重複インサートは database.py 側で安全に無視(False返却)されます
                        inserted = self.db.insert_history(
                            record_id=str(record_id),
                            history_type=history_type,
                            timestamp=timestamp,
                            history_tag=history_tag
                        )
                        
                        if inserted:
                            logger.info(f"Successfully saved new record {record_id} to database.")
                        else:
                            logger.debug(f"Record {record_id} already exists in database.")
                        
                        # ロック側から削除
                        # DB保存が完了しているか、すでにDBに存在する履歴であれば消去して安全
                        deleted = await sesame.delete_history_record(record_id)
                        if deleted:
                            processed_count += 1
                        else:
                            # 削除に失敗した場合は一旦同期ループを中断する
                            # (同じ履歴が何度も読み込まれて無限ループになるのを防ぐため)
                            logger.error(f"Failed to delete record {record_id} from device. Aborting loop to prevent duplicate fetching.")
                            break
                        
                        # BLEパケット送受信間の短いディレイ
                        await asyncio.sleep(0.1)
                        
                logger.info(f"BLE Synchronization finished. Integrated {processed_count} new history records.")
                return processed_count
                
            except asyncio.TimeoutError:
                logger.error("Connection or login to Sesame device timed out. Check distance and BLE signal strength.")
                return 0
            except SesameConnectionError as e:
                logger.error(f"BLE Connection failed: {e}")
                return 0
            except Exception as e:
                logger.error(f"Unexpected error during BLE sync: {e}\n{traceback.format_exc()}")
                return 0
