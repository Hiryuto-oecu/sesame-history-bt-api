import asyncio
import logging
import time
import uuid
from typing import Optional

from database import Database
from config import settings
from sesame_ble import Sesame5WithHistory

# ログ設定
logger = logging.getLogger("sesame_history.sync_service")

class SyncService:
    """
    SESAMEスマートロックと常時BLE接続を維持し、
    状態変化（施錠・解錠）をリアルタイムで検知してローカルDBに記録するサービス。
    """
    def __init__(self, db: Database):
        self.db = db
        self.is_running = False
        self._main_task: Optional[asyncio.Task] = None
        self._last_state: Optional[str] = None  # "locked", "unlocked", または None
        self._client: Optional[Sesame5WithHistory] = None

    def start(self):
        """
        リアルタイム状態監視タスクを開始します。
        """
        if not self.is_running:
            self.is_running = True
            self._last_state = None  # 起動時に現在の状態を再確認するためにクリア
            self._main_task = asyncio.create_task(self._monitor_loop())
            logger.info("Real-time monitoring service started.")

    def stop(self):
        """
        リアルタイム状態監視タスクを停止します。
        """
        if self.is_running:
            self.is_running = False
            if self._main_task:
                self._main_task.cancel()
            logger.info("Real-time monitoring service stopped.")

    async def _monitor_loop(self):
        """
        常時接続を試み、接続が切断された場合は自動的に再接続を繰り返すループ処理。
        """
        # サーバー起動時に、DBの初期化やWeb APIの立ち上がりを数秒待ちます
        await asyncio.sleep(3)

        while self.is_running:
            try:
                # 設定値のチェック
                if (settings.sesame_mac_address == "00:00:00:00:00:00" or 
                        settings.sesame_secret_key == "00000000000000000000000000000000"):
                    logger.warning("SESAME address or secret key is not configured. Skipping connection. Please edit your '.env' file.")
                    await asyncio.sleep(20)
                    continue

                logger.info(f"Attempting to connect to SESAME device at: {settings.sesame_mac_address}")
                
                # Sesame5 クラスを初期化 (reconnect_attempts を多めに設定してライブラリ側の再試行も生かします)
                self._client = Sesame5WithHistory(
                    settings.sesame_mac_address,
                    secret_key=settings.sesame_secret_key,
                    reconnect_attempts=3
                )

                # 非同期コンテキストマネージャーを使用してログイン接続を確立
                async with self._client as sesame:
                    logger.info("Successfully connected and logged in via BLE. Registering status change listener...")
                    
                    # 状態更新イベントのコールバックを登録
                    unregister = sesame.register_mech_status_callback(self._on_status_updated)
                    
                    try:
                        # 接続が維持されている間、ループを継続
                        # 接続が切断された場合、sesame.is_connected が False になりループを抜けます
                        while self.is_running and sesame.is_connected:
                            await asyncio.sleep(3)
                    finally:
                        unregister()  # コールバックを解除
                        
                logger.warning("BLE Session closed. Reconnection loop will restart in 10 seconds...")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Connection error in monitor loop: {e}. Reconnection will be attempted in 15 seconds.")
                await asyncio.sleep(15)

            await asyncio.sleep(10)

    def _on_status_updated(self, sesame, mech_status):
        """
        スマートロックの状態が更新された時に実行されるコールバック。
        前回の状態から施錠・解錠の状態が変化したことを検知してDBに記録します。
        """
        try:
            is_locked = mech_status.is_in_lock_range
            is_unlocked = mech_status.is_in_unlock_range
            
            # 現在の状態を判定
            current_state = None
            if is_locked:
                current_state = "locked"
            elif is_unlocked:
                current_state = "unlocked"

            # 状態が判別できない（中間地点など）場合は処理をスキップ
            if current_state is None:
                return

            # 初回コールバック時は基準状態の記録のみを行い、2回目以降で状態が変わった場合に履歴登録を行います
            if self._last_state is not None:
                if self._last_state != current_state:
                    logger.info(f"Lock status change detected: {self._last_state} -> {current_state}")
                    
                    # 履歴のインサート情報構築
                    history_type = 1 if current_state == "locked" else 2  # 1: 施錠, 2: 解錠
                    state_label = "施錠 (リアルタイム検知)" if current_state == "locked" else "解錠 (リアルタイム検知)"
                    
                    # タイムスタンプベースで重複しない一意なレコードIDを生成
                    record_id = f"rt_{int(time.time())}_{uuid.uuid4().hex[:6]}"
                    timestamp = int(time.time())
                    
                    # データベースへ登録
                    inserted = self.db.insert_history(
                        record_id=record_id,
                        history_type=history_type,
                        timestamp=timestamp,
                        history_tag=f"{state_label} (バッテリー: {mech_status.battery_percentage}%)"
                    )
                    
                    if inserted:
                        logger.info(f"Successfully recorded status change to database: {current_state}")
            else:
                # 初回検知時（サーバー起動直後）の状態を保存
                logger.info(f"Initial lock state monitored: {current_state} (Battery: {mech_status.battery_percentage}%)")
                
            # 状態キャッシュを更新
            self._last_state = current_state

        except Exception as e:
            logger.error(f"Error handling lock status update: {e}")

    async def sync_now(self) -> int:
        """
        リアルタイム方式への移行に伴い、即時同期は現在の接続状態をリフレッシュする処理に変更されます。
        常に接続して監視しているため、通常は自動的に最新状態が記録されます。
        """
        # 手動で「同期」を押された場合、接続が生きていれば現在の状態をDBへ強制記録/再確認します
        if self._client and self._client.is_connected:
            try:
                status = self._client.mech_status
                self._on_status_updated(self._client, status)
                return 1
            except Exception as e:
                logger.error(f"Manual status check failed: {e}")
        return 0
