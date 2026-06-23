# SESAME Bluetooth 履歴サーバー (SESAME Bluetooth History Server)

CANDY HOUSE社のスマートロック **SESAME 5 / 5 Pro** シリーズとBluetooth Low Energy (BLE) で直接通信し、本体の開閉状態をリアルタイムで監視・検知した履歴をSQLiteにローカル保存し、Web APIおよびダッシュボード画面として配信するPython製サーバーです。

[English setup instructions are here (README.md)](README.md)

---

### 特徴
*   **リアルタイム状態監視**: バックグラウンドで常時BLE接続を維持し、スマートロックの施錠・解錠が発生した瞬間にその状態変化イベント（コールバック）を検知してローカルDBに記録します。
*   **公式アプリと完全共存**: スマートロック本体のメモリ消去は一切行わないため、公式スマートフォンアプリや公式クラウドの履歴表示に影響を与えません（履歴抜けが発生しません）。
*   **高速なレスポンス**: BLE通信は接続確立に数秒〜十数秒かかるため、APIはローカルDB内のデータを即座に返す設計にすることで高い安定性を実現しています。
*   **美しいWeb UI**: ガラスモルフィズムを取り入れたダークモード対応のダッシュボードを搭載しており、履歴タイムラインの閲覧や現在の接続状態の確認が可能です。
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
サーバーは常時接続状態で待機し、SESAMEスマートロックが操作された際に自動でそのイベントを検知して履歴に追加します。
*※ サーバーが停止している間に発生した履歴は同期されませんので、常時稼働させておくことをお勧めします。*
