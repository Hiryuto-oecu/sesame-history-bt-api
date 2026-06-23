#!/bin/bash
echo "==================================================="
echo "  SESAME Bluetooth History Server Bootstrapper (Mac/Linux)"
echo "==================================================="
echo ""
echo "Preparing environment..."

# 仮想環境の存在確認
if [ ! -d "venv" ]; then
    echo "[ERROR] Virtual environment 'venv' not found."
    echo "Please create a virtual environment and install dependencies first:"
    echo "  python3 -m venv venv"
    echo "  source venv/bin/activate"
    echo "  pip install -r requirements.txt"
    exit 1
fi

echo "Starting FastAPI Web Server on http://localhost:8000 ..."
echo ""

# サーバーの起動
./venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
