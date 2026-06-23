# SESAME Bluetooth 履歴サーバー (SESAME Bluetooth History Server)

CANDY HOUSE社のスマートロック **SESAME 5 / 5 Pro** シリーズとBluetooth Low Energy (BLE) で直接通信し、本体メモリに記録された開閉履歴をSQLiteにローカル保存した上で、Web APIおよびダッシュボード画面として配信するPython製サーバーです。

[English setup instructions are here (README.md)](README.md)

---

### 特徴
*   **ローカル同期**: バックグラウンドで定期的にBLE経由で同期を行い、新規履歴をSQLiteデータベースに蓄積後、デバイスのフラッシュメモリから消去してメモリ溢れを防ぎます。
*   **高速なレスポンス**: BLE通信は接続確立に数秒〜十数秒かかるため、APIはローカルDB内のデータを即座に返す設計にすることで高い安定性を実現しています。
*   **美しいWeb UI**: ガラスモルフィズムを取り入れたダークモード対応のダッシュボードを搭載しており、履歴タイムラインの閲覧や手動での同期トリガーが可能です。
*   **マルチOS対応**: **Windows** および **macOS** に完全対応しています。

---

### 動作要件
*   Python 3.10 以上
*   Bluetooth 4.0 以上に対応したPC・サーバー
*   SESAME 5 / 5 Pro (SesameOS3搭載)
*   対象スマートロックの **Secret Key**（公式アプリのオーナー/マネージャー共有用QRコードから抽出可能）

---

### セットアップと利用方法

#### 1. 開発環境の準備
仮想環境を作成し、必要なライブラリをインストールします。

**Windows (PowerShellの場合):**
```powershell
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
```

**macOS / Linuxの場合:**
```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

#### 2. 起動とデバイスアドレスの特定
スキャナーを利用するため、一度サーバーを起動します。

*   **Windows**: `run.bat` をダブルクリックして起動します。
*   **macOS / Linux**: ターミナルで `chmod +x run.sh && ./run.sh` を実行して起動します。

サーバーが起動（`http://localhost:8000`）したら、ブラウザで次のURLにアクセスします：
```
http://localhost:8000/api/scan
```
周辺のセサミデバイスのスキャンが開始されます。表示されたリストからご自身のロックを特定し、`"address"` をコピーします。
*   **Windowsの場合**: 物理的なBluetooth **MACアドレス**（例: `AA:BB:CC:DD:EE:FF`）が表示されます。
*   **macOSの場合**: OSのセキュリティ制限により物理MACアドレスはマスクされます。代わりに表示される **UUID形式の文字列**（例: `A1B2C3D4-E5F6-7A8B-9C0D-1E2F3A4B5C6D`）をコピーしてください。

#### 3. 設定ファイル (`.env`) の編集
プロジェクトのルートにある `.env` ファイルを開き、取得したアドレスとシークレットキーを入力します。
```ini
# Windowsの場合はMACアドレス、macOSの場合は取得したUUIDを記述します
SESAME_MAC_ADDRESS=スキャンしたアドレスまたはUUID

# QRコードから抽出した32文字の16進数Secret Keyを設定します
SESAME_SECRET_KEY=あなたのシークレットキー
```

#### 4. ダッシュボードの利用
設定を保存後、サーバーを再度起動し、ブラウザで **`http://localhost:8000/`** にアクセスします。
**「今すぐ同期」** ボタンを押して、最初の履歴同期を行ってください。
