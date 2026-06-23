import asyncio
import logging
import struct
from typing import Optional, List, Dict, Any

from gomalock import Sesame5
from gomalock._const import ItemCode, ResultCode
from gomalock._exc import SesameOperationError, SesameConnectionError
from gomalock._protocol_types import SesameCommand, ScannedSesameDevice
from gomalock._scanner import BleakScanner

# ログ設定
logger = logging.getLogger("sesame_history.sesame_ble")

# 履歴タグタイプ（操作手段やユーザーの種別を示す）の定義
# 公式ドキュメントに記載のあるタイプ値をマッピング
HISTORY_TAG_TYPES = {
    0x0000: "NFC Card",
    0x0001: "Fingerprint",
    0x0002: "Password",
    0x0003: "Face",
    0x0004: "Palm vein",
    0x0005: "TouchPro",
    0x0006: "Touch",
    0x0007: "Open Sensor",
    0x0008: "FacePro",
    0x0009: "Face",
    0x000A: "Remote",
    0x000B: "Remote nano",
    0x000C: "Biz User",
    0x000D: "Web API",
    0x000E: "Android BLE",
    0x000F: "iOS BLE",
}

# 履歴タイプ（施錠/解錠などのステータス）の日本語マッピング
# 未定義の数値は "Unknown (値)" として扱います
HISTORY_TYPE_MAPPING = {
    1: "手動施錠",
    2: "手動解錠",
    3: "BLE施錠",
    4: "BLE解錠",
    5: "オートロック",
    6: "オートアンロック",
    7: "WebAPI施錠",
    8: "WebAPI解錠",
    15: "施錠失敗 (ドライブエラー)",
    16: "外部連携施錠",
    17: "外部連携解錠",
}

class Sesame5WithHistory(Sesame5):
    """
    Sesame5の基本制御機能に加え、Bluetooth経由での履歴読み出しおよび
    読み出し済み履歴の削除機能を実装した拡張クラス。
    """

    async def read_oldest_history(self) -> Optional[Dict[str, Any]]:
        """
        スマートロック本体のメモリに保存されている「最も古い履歴レコード」を1件読み出します。
        履歴が存在しない場合は None を返します。
        """
        try:
            # 履歴要求コマンドの送信
            # 送信ペイロード b"\x01" (最古の履歴を読み出し、消去はしない)
            response = await self._os3_device.send_command(
                SesameCommand(ItemCode.HISTORY, b"\x01"),
                should_encrypt=True
            )
            
            payload = response.payload
            if len(payload) < 16:
                logger.warning(f"Received invalid short history payload: {payload.hex()}")
                return None

            # ペイロード構造パース
            # 0~3: recordId (4B), 4: type (1B), 5~8: timestamp (4B), 9~15: mech_status (7B)
            record_id = int.from_bytes(payload[0:4], "little")
            history_type_val = payload[4]
            timestamp = int.from_bytes(payload[5:9], "little")
            
            # history_type_val を人間が読める文字列に変換
            history_type_str = HISTORY_TYPE_MAPPING.get(history_type_val, f"不明 ({history_type_val})")

            # 16バイト目以降がある場合は、可変長パラメータ（操作ユーザー情報やNFCカードIDなど）
            history_tag = ""
            if len(payload) > 16:
                param_bytes = payload[16:]
                if len(param_bytes) >= 2:
                    tag_type = int.from_bytes(param_bytes[0:2], "little")
                    tag_name = HISTORY_TAG_TYPES.get(tag_type, f"不明のタグ ({hex(tag_type)})")
                    value_bytes = param_bytes[2:]
                    
                    try:
                        # 文字列としてのデコードを試みる
                        val_str = value_bytes.decode("utf-8").strip("\x00")
                        history_tag = f"{tag_name}: {val_str}" if val_str else tag_name
                    except UnicodeDecodeError:
                        # バイナリデータ（NFCカードのUIDなど）は16進数文字列へ変換
                        val_hex = value_bytes.hex().upper()
                        history_tag = f"{tag_name} (ID: {val_hex})"
                else:
                    history_tag = f"パラメータ: {param_bytes.hex()}"
            else:
                # 物理的なサムターン操作（手動）などの場合は追加パラメータなし
                history_tag = "手動操作"

            return {
                "record_id": record_id,
                "history_type": history_type_val,
                "history_type_name": history_type_str,
                "timestamp": timestamp,
                "history_tag": history_tag
            }

        except SesameOperationError as e:
            # デバイスから NOT_FOUND が返ってきた場合は、履歴が空であることを示す
            if e.result_code == ResultCode.NOT_FOUND:
                logger.debug("No history record found on device (NOT_FOUND)")
                return None
            else:
                logger.error(f"Sesame error code received during history read: {e.result_code.name}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error during history read: {e}")
            raise

    async def delete_history_record(self, record_id: int) -> bool:
        """
        指定したレコードIDの履歴をスマートロック側から削除します。
        
        Args:
            record_id: 削除する履歴の4バイトID
        """
        try:
            # SSM2_ITEM_CODE_HISTORY_DELETE (18) + record_id (4B)
            payload = record_id.to_bytes(4, "little")
            await self._os3_device.send_command(
                SesameCommand(ItemCode.SSM2_ITEM_CODE_HISTORY_DELETE, payload),
                should_encrypt=True
            )
            logger.info(f"Deleted history record {record_id} from lock memory.")
            return True
        except Exception as e:
            logger.error(f"Failed to delete history record {record_id} from device: {e}")
            return False


async def scan_sesame_devices(timeout: int = 10) -> List[Dict[str, Any]]:
    """
    周辺のSESAMEデバイスをBLEスキャンして一覧を返します。
    MACアドレスの特定に使用します。
    """
    logger.info(f"Scanning for SESAME devices (timeout={timeout}s)...")
    found_devices = []
    
    # gomalock は UUID_SERVICE = "0000fd81-0000-1000-8000-00805f9b34fb" を使用
    # ここでは BleakScanner を使って周辺をスキャンし、製造元データ等からセサミデバイスを絞り込みます
    try:
        from gomalock._scanner import scan_devices
        devices = await scan_devices(timeout=timeout)
        for dev in devices:
            found_devices.append({
                "address": dev.address,
                "model": dev.advertisement_data.product_model.name,
                "uuid": str(dev.advertisement_data.device_uuid),
                "is_registered": dev.advertisement_data.is_registered
            })
    except Exception as e:
        logger.error(f"BLE Scan failed: {e}")
        # フォールバックとして通常の BleakScanner も考慮可能ですが、
        # gomalockのscan_devicesが機能すればそちらが最も正確です。
        
    return found_devices
