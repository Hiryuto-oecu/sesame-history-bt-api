# SESAME Bluetooth History Server

A Web/API server built with Python (FastAPI) that communicates with CANDY HOUSE's **SESAME 5** smart lock series over Bluetooth Low Energy (BLE) to monitor status changes and log lock/unlock history locally in real-time.

[日本語のセットアップ手順はこちら (README.ja.md)](README.ja.md)

---

### Features
*   **Real-Time Status Monitoring**: Keeps a constant BLE connection to the Sesame device, listens for state changes (locked/unlocked) in real-time, and records them to a local SQLite database.
*   **Zero App Impact**: Does **not** delete any history records from the lock's flash memory, ensuring that the official mobile app and official cloud history remain completely unaffected and synchronized.
*   **Fast API Response**: Decouples slow BLE operations from API calls by serving history directly from the local DB.
*   **Premium Web UI**: Features a beautiful glassmorphism dark-mode dashboard to monitor history and view device connection status.
*   **Multi-Platform Support**: Fully compatible with both **Windows** and **macOS**.

---

### Prerequisites
*   Python 3.10 or higher
*   A PC/Server with Bluetooth 4.0+ support
*   A SESAME 5 / 5 Pro smart lock (SesameOS3)
*   The device's **Secret Key** (Hexadecimal key derived from the owner/manager QR sharing code)

---

### Setup & Installation

#### 1. Prepare Environment
Create a virtual environment and install the required dependencies:

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

#### 2. Run the Server & Identify Device Address
Start the server to use the scan utility:

*   **Windows:** Double-click `run.bat`
*   **macOS / Linux:** Run `chmod +x run.sh && ./run.sh`

Once the server starts (on `http://localhost:8000`), open your browser and navigate to:
```
http://localhost:8000/api/scan
```
This API will scan for nearby Sesame devices. Locate your lock and note the `"address"`:
*   **On Windows**: This will be the physical Bluetooth **MAC Address** (e.g. `AA:BB:CC:DD:EE:FF`).
*   **On macOS**: Due to OS security constraints, physical MAC addresses are hidden. Copy the generated **UUID string** (e.g., `A1B2C3D4-E5F6-7A8B-9C0D-1E2F3A4B5C6D`) instead.

#### 3. Edit Configuration (`.env`)
Copy `.env.template` to `.env` (or edit the auto-generated `.env`):
```ini
# For Windows, set the MAC address. For macOS, set the scanned UUID.
SESAME_MAC_ADDRESS=your-scanned-address-or-uuid

# Set the 32-character hexadecimal Secret Key extracted from your QR code
SESAME_SECRET_KEY=your_secret_key_hex
```

#### 4. Access the Dashboard
Restart the server (via `run.bat` or `run.sh`) and open **`http://localhost:8000/`** in your browser.
The server will now automatically record lock and unlock events in real-time as they happen.