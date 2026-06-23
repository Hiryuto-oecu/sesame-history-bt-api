import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from database import Database
from sync_service import SyncService
from sesame_ble import scan_sesame_devices

# ログ設定
# サーバーコンソールへの出力と、ファイル server.log への永続化を行います
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("server.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("sesame_history.main")

# データベースおよびバックグラウンド同期サービスの初期化
db = Database(settings.db_path)
sync_service = SyncService(db)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPIの起動時と停止時のライフサイクルイベントを管理します。
    """
    logger.info("=== Starting SESAME History Web Server ===")
    # バックグラウンドでの定期BLE同期を開始
    sync_service.start()
    yield
    logger.info("=== Stopping SESAME History Web Server ===")
    # バックグラウンド同期を安全に停止
    sync_service.stop()

# FastAPIアプリケーション定義
app = FastAPI(
    title="SESAME History BT API",
    description="Bluetooth API経由でSESAMEスマートロックの開閉履歴を取得しホストするWebサーバー",
    version="1.0.0",
    lifespan=lifespan
)

@app.get("/api/status")
async def get_status():
    """
    サーバーの現在の設定およびデータベース内の履歴総数を取得します。
    """
    try:
        total_records = db.get_total_count()
        return {
            "mac_address": settings.sesame_mac_address,
            "sync_interval": settings.sync_interval,
            "total_records": total_records,
            "db_path": settings.db_path
        }
    except Exception as e:
        logger.error(f"Failed to get server status: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/api/history")
async def get_history(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0)
):
    """
    SQLiteに保存されている開閉履歴を最新順で返します。
    """
    try:
        records = db.get_history(limit=limit, offset=offset)
        return records
    except Exception as e:
        logger.error(f"Failed to fetch history from database: {e}")
        raise HTTPException(status_code=500, detail="Database retrieval failed")

@app.post("/api/sync")
async def trigger_sync():
    """
    手動でBLE同期処理を即時に起動します。
    """
    # 初期値（未設定状態）での動作を防止
    if (settings.sesame_mac_address == "00:00:00:00:00:00" or 
            settings.sesame_secret_key == "00000000000000000000000000000000"):
        logger.warning("Trigger sync failed: Device is not configured.")
        raise HTTPException(
            status_code=400,
            detail="SESAME MAC address or Secret Key is not configured. Please edit '.env' file first."
        )

    try:
        logger.info("Manual synchronization triggered via Web API.")
        # 同期を実行して取得した新規件数を返す
        count = await sync_service.sync_now()
        return {
            "status": "success",
            "synchronized_count": count
        }
    except Exception as e:
        logger.error(f"Manual sync failed: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to sync with Sesame device: {str(e)}"
        )

@app.get("/api/scan")
async def scan_nearby_devices(timeout: int = Query(default=10, ge=3, le=30)):
    """
    周辺のSESAMEデバイスをBLEスキャンします。
    デバイスのMACアドレスを特定するために使用します。
    """
    try:
        devices = await scan_sesame_devices(timeout=timeout)
        return {
            "status": "success",
            "devices": devices
        }
    except Exception as e:
        logger.error(f"Device scanning failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to scan BLE devices: {str(e)}"
        )

# ルートURLアクセス時のダッシュボード画面配信
@app.get("/", response_class=HTMLResponse)
async def read_dashboard():
    static_file_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(static_file_path):
        return FileResponse(static_file_path)
    else:
        logger.error(f"Dashboard HTML not found at: {static_file_path}")
        return HTMLResponse(
            content="<h1>SESAME Dashboard template not found. Please verify the installation.</h1>",
            status_code=404
        )
